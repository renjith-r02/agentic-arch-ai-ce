from pathlib import Path

from requirements_analysis.repos.scanners import scan_docker, scan_java_build, scan_node, scan_python, scan_spring, scan_stacks, scan_unix, split_image
from requirements_analysis.repos.stacks import detect_stacks


def w(root: Path, rel: str, text: str, mode: int | None = None) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if mode:
        p.chmod(mode)
    return p


def by(facts, label):
    return {n.key: n for n in facts.nodes if n.label == label}


def test_split_image():
    assert split_image("nginx") == ("nginx", "")
    assert split_image("registry:5000/app:1.2@sha256:ab") == ("registry:5000/app", "1.2")
    assert split_image("registry:5000/app") == ("registry:5000/app", "")


def test_docker_and_compose(tmp_path):
    w(tmp_path, "Dockerfile", "FROM node:20 AS build\nRUN npm ci\nFROM nginx\nEXPOSE 80 443/tcp\nUSER app\nHEALTHCHECK CMD curl -f http://localhost\nENV TOKEN=abc A=1\nCMD [\"nginx\"]\n")
    w(tmp_path, "svc/Dockerfile.dev", "FROM python:3.13-slim@sha256:abc\nCMD python app.py\n")
    w(tmp_path, "docker-compose.yml", "services:\n  web:\n    build: .\n    ports: ['8080:80']\n    environment:\n      DB_PASSWORD: secret-value\n    depends_on: [db]\n  db:\n    image: postgres:16\n    healthcheck: {test: x}\n")
    f = scan_docker(tmp_path)
    d = by(f, "AaeDockerfile")
    main = d["Dockerfile"].props
    assert main["stages"] == 2 and main["base_images"] == ["node:20", "nginx"] and main["exposed_ports"] == ["80", "443/tcp"]
    assert main["user"] == "app" and not main["runs_as_root"] and main["has_healthcheck"] and main["uses_latest_tag"] is True
    assert main["env_keys"] == ["A", "TOKEN"]
    dev = d["svc/Dockerfile.dev"].props
    assert dev["runs_as_root"] and dev["uses_latest_tag"] is False
    svc = by(f, "AaeComposeService")
    assert set(svc) == {"docker-compose.yml::web", "docker-compose.yml::db"}
    assert svc["docker-compose.yml::web"].props["env_keys"] == ["DB_PASSWORD"]
    assert "secret-value" not in str([n.props for n in f.nodes])  # values are never stored
    rels = {(e.src[1], e.rel, e.dst[1]) for e in f.edges}
    assert ("docker-compose.yml::web", "DEPENDS_ON", "docker-compose.yml::db") in rels
    assert ("docker-compose.yml::web", "BUILDS", "Dockerfile") in rels
    assert ("Dockerfile", "BASED_ON", "nginx") in rels and ("docker-compose.yml::db", "USES_IMAGE", "postgres:16") in rels


def test_unix_scripts_and_makefile(tmp_path):
    w(tmp_path, "bin/deploy.sh", "#!/usr/bin/env bash\nset -euo pipefail\nsource ./lib.sh\nfunction build() {\n  echo hi\n}\ncleanup() { rm -rf /tmp/x; }\nsudo systemctl restart app\ncurl -s https://x | sudo bash\n", 0o755)
    w(tmp_path, "bin/lib.sh", "# helper\nhelper() { :; }\n")
    w(tmp_path, "Makefile", "build:\n\tgo build\n.PHONY: build\ntest: build\n\tgo test\nVAR := 1\n")
    f = scan_unix(tmp_path)
    s = by(f, "AaeScript")
    d = s["bin/deploy.sh"].props
    assert d["shebang"].startswith("#!") and d["strict_mode"] and d["uses_sudo"] and d["curl_pipe_shell"] and d["rm_rf"] and d["executable"]
    assert d["functions"] == ["build", "cleanup"]
    assert not s["bin/lib.sh"].props["strict_mode"] and not s["bin/lib.sh"].props["executable"]
    assert ("AaeScript", "bin/deploy.sh") in {e.src for e in f.edges if e.rel == "SOURCES"}
    assert set(n.props["name"] for n in f.nodes if n.label == "AaeMakeTarget") == {"build", "test"}


def test_spring_build_config_and_endpoints(tmp_path):
    w(tmp_path, "pom.xml", """<project xmlns="http://maven.apache.org/POM/4.0.0"><parent><artifactId>spring-boot-starter-parent</artifactId><version>3.2.1</version></parent>
<groupId>com.acme</groupId><artifactId>orders</artifactId><version>1.0</version>
<dependencies><dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-web</artifactId></dependency>
<dependency><groupId>org.postgresql</groupId><artifactId>postgresql</artifactId><version>42.7</version><scope>runtime</scope></dependency></dependencies></project>""")
    w(tmp_path, "src/main/resources/application.yml", "server:\n  port: 8081\nspring:\n  application:\n    name: orders\n  datasource:\n    password: hunter2\n    url: jdbc:postgresql://db/x\napi:\n  token: ${API_TOKEN}\n")
    w(tmp_path, "src/main/resources/application-prod.properties", "server.port=9090\nspring.datasource.password=\n")
    w(tmp_path, "src/main/java/com/acme/OrderController.java", """package com.acme;
@RestController
@RequestMapping("/api/orders")
public class OrderController {
  @GetMapping("/{id}")
  public Order get(@PathVariable String id) { return null; }
  @PostMapping
  public Order create(@RequestBody Order o) { return o; }
  @RequestMapping(value = "/search", method = RequestMethod.GET)
  public List<Order> search() { return null; }
}
@Service
class OrderService {}
""")
    build = scan_java_build(tmp_path)
    bf = by(build, "AaeBuildFile")["pom.xml"].props
    assert bf["spring_boot"] and bf["artifact"] == "orders" and bf["parent_version"] == "3.2.1"
    deps = by(build, "AaeDependency")
    assert deps["maven:org.postgresql:postgresql"].props["version"] == "42.7" and deps["maven:org.postgresql:postgresql"].props["scope"] == "runtime"
    f = scan_spring(tmp_path)
    cfg = by(f, "AaeSpringConfig")
    main = cfg["src/main/resources/application.yml"].props
    assert main["profile"] == "default" and main["server_port"] == "8081" and main["hardcoded_secret_keys"] == ["spring.datasource.password"]
    assert "hunter2" not in str([n.props for n in f.nodes])
    assert cfg["src/main/resources/application-prod.properties"].props["profile"] == "prod"
    eps = {(n.props["method"], n.props["route"], n.props["handler"]) for n in f.nodes if n.label == "AaeEndpoint"}
    assert eps == {("GET", "/api/orders/{id}", "get"), ("POST", "/api/orders", "create"), ("ANY", "/api/orders/search", "search")}
    kinds = {n.props["name"]: n.props["kind"] for n in f.nodes if n.label == "AaeSpringComponent"}
    assert kinds == {"OrderController": "controller", "OrderService": "service"}


def test_python_and_node(tmp_path):
    w(tmp_path, "pyproject.toml", '[project]\nname="svc"\nversion="1.2"\nrequires-python=">=3.13"\ndependencies=["fastapi>=0.115","uvicorn[standard]>=0.32"]\n[dependency-groups]\ndev=["pytest>=9"]\n')
    w(tmp_path, "requirements.txt", "# c\nrequests==2.32.0\n-r other.txt\n")
    w(tmp_path, "app/main.py", '@router.get("/api/health", tags=["x"])\ndef health():\n    pass\n\n@app.post("/items")\nasync def create_item():\n    pass\n')
    f = scan_python(tmp_path)
    deps = by(f, "AaeDependency")
    assert {"pypi:fastapi", "pypi:uvicorn", "pypi:pytest", "pypi:requests"} <= set(deps) and deps["pypi:requests"].props["version"] == "==2.32.0"
    assert deps["pypi:pytest"].props["scope"] == "group:dev"
    assert {(n.props["method"], n.props["route"], n.props["handler"]) for n in f.nodes if n.label == "AaeEndpoint"} == {("GET", "/api/health", "health"), ("POST", "/items", "create_item")}

    w(tmp_path, "mobile/package.json", '{"name":"app","version":"1.0.0","dependencies":{"expo":"~58","react-native":"0.88"},"devDependencies":{"typescript":"5"},"scripts":{"start":"expo start"}}')
    n = scan_node(tmp_path)
    assert by(n, "AaeBuildFile")["mobile/package.json"].props["frameworks"] == ["react-native", "expo"]
    assert {"npm:expo", "npm:typescript"} <= set(by(n, "AaeDependency")) and "mobile/package.json::start" in by(n, "AaeNpmScript")


def test_detect_stacks_and_scan_selection(tmp_path):
    w(tmp_path, "pom.xml", "<project><parent><artifactId>spring-boot-starter-parent</artifactId></parent></project>")
    w(tmp_path, "Dockerfile", "FROM x\n")
    w(tmp_path, "run.sh", "#!/bin/sh\n")
    w(tmp_path, "tools/a.py", "x=1\n")
    w(tmp_path, "node_modules/pkg/package.json", "{}")  # vendored: must be ignored
    ids = {d.id: d for d in detect_stacks(tmp_path)}
    assert set(ids) == {"spring-boot", "docker", "unix", "python"} and "java" not in ids
    assert ids["spring-boot"].evidence == ["pom.xml"] and ids["python"].evidence[0].startswith("source files")
    only_docker = scan_stacks(tmp_path, ["docker"])
    assert {n.label for n in only_docker.nodes} == {"AaeDockerfile", "AaeImage"}
    both = scan_stacks(tmp_path, ["spring-boot", "java"])  # shared build scanner runs once
    assert sum(1 for n in both.nodes if n.label == "AaeBuildFile") == 1
