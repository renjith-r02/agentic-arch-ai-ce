import type { ClassMatch, ImpactComponent, SubTaskDetail } from '@/types';

/** Existing code that belongs to one task: impacted components (impact analysis) and related classes (by purpose). */
export type TaskCode = { components: ImpactComponent[]; classes: ClassMatch[] };

/** A task and an item must share at least this many words for the item to be shown under the task. */
const MIN_SHARED_WORDS = 2;
const MIN_WORD_LENGTH = 3;
const STOP_WORDS = new Set(['the', 'and', 'for', 'with', 'that', 'this', 'from', 'into', 'shall', 'should', 'will', 'can', 'are', 'its', 'via', 'new', 'add', 'use', 'any', 'all']);

/** Lower-case words of a text; snake_case, kebab-case, paths and camelCase are split into their words. */
export function wordsOf(text: string): Set<string> {
  const spaced = text.replace(/([a-z0-9])([A-Z])/g, '$1 $2');
  const words = spaced.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length >= MIN_WORD_LENGTH && !STOP_WORDS.has(w));
  return new Set(words);
}

function sharesEnoughWords(task: Set<string>, item: Set<string>): boolean {
  let shared = 0;
  for (const word of item) {
    if (task.has(word)) shared += 1;
    if (shared >= MIN_SHARED_WORDS) return true;
  }
  return false;
}

const taskWords = (task: SubTaskDetail) => wordsOf(`${task.title} ${task.description}`);
const componentWords = (c: ImpactComponent) => wordsOf(`${c.symbol} ${c.path} ${c.changeNeeded} ${c.why}`);
const classWords = (c: ClassMatch) => wordsOf(`${c.name} ${c.path} ${c.summary}`);

/** The impacted components and related classes whose words overlap with the task's title and description. */
export function matchTaskCode(task: SubTaskDetail, components: ImpactComponent[], classes: ClassMatch[]): TaskCode {
  const words = taskWords(task);
  return {
    components: components.filter((c) => sharesEnoughWords(words, componentWords(c))),
    classes: classes.filter((c) => sharesEnoughWords(words, classWords(c))),
  };
}

/** What matched no task, so nothing the analysis found is lost from the screen. */
export function unmatchedCode(tasks: SubTaskDetail[], components: ImpactComponent[], classes: ClassMatch[]): TaskCode {
  const matched = tasks.map((t) => matchTaskCode(t, components, classes));
  return {
    components: components.filter((c) => !matched.some((m) => m.components.includes(c))),
    classes: classes.filter((c) => !matched.some((m) => m.classes.includes(c))),
  };
}
