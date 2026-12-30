import type { OnboardingData, User } from '@/types';
import { SelectInput, TextArea, TextInput } from '@/components/ui';
import { Avatar } from '@/components/ui';
import { BrowseFolderButton } from '../BrowseFolderButton';
import { newRepositoryDraft, type Errors } from '../onboardingReducer';
import { TechStackSelect } from '../TechStackSelect';
import styles from '../Onboarding.module.css';

interface Props {
  data: OnboardingData;
  errors: Errors;
  users: User[];
  techOptions: string[];
  onChange: (patch: Partial<OnboardingData>) => void;
}

export function ProjectDetailsStep({ data, errors, users, techOptions, onChange }: Props) {
  const owner = users.find((u) => u.id === data.ownerId);
  const setPrimary = (location: string) => {
    const [first, ...rest] = data.repositories;
    onChange({ repositories: [{ ...(first ?? newRepositoryDraft()), location, inspect: undefined, stacks: undefined }, ...rest] });
  };
  return (
    <div className={styles.formStack}>
      <TextInput label="Project Name" required placeholder="Enter project name" value={data.name} error={errors.name} onChange={(e) => onChange({ name: e.target.value })} autoFocus />
      <TextInput label="Id prefix (optional)" placeholder="e.g. AAE" maxLength={8} hint="Prefix of the internal ids: REQ-AAE-01, TSK-AAE-01, TC-AAE-01, BUG-AAE-01. Derived from the name when empty." value={data.acronym} error={errors.acronym} onChange={(e) => onChange({ acronym: e.target.value.toUpperCase() })} />
      <TextArea label="Description" required placeholder="Enter project description" maxLength={500} value={data.description} error={errors.description} onChange={(e) => onChange({ description: e.target.value })} />
      <SelectInput label="Owner" required value={data.ownerId} error={errors.ownerId} onChange={(e) => onChange({ ownerId: e.target.value })} leading={owner && <Avatar name={owner.name} size="sm" />}>
        {users.map((u) => (
          <option key={u.id} value={u.id}>
            {u.name}
          </option>
        ))}
      </SelectInput>
      <TechStackSelect options={techOptions} value={data.techStack} error={errors.techStack} onChange={(techStack) => onChange({ techStack })} />
      <TextInput
        label="Primary repository"
        required
        placeholder="/Users/me/code/my-service  or  https://github.com/organization/project"
        hint="Local folder or git URL. Add more repositories in the next step."
        value={data.repositories[0]?.location ?? ''}
        error={errors.repositories}
        onChange={(e) => setPrimary(e.target.value)}
      />
      <div className={styles.browseRow}>
        <BrowseFolderButton current={data.repositories[0]?.location ?? ''} label="Browse for the primary repository folder" onPick={setPrimary} />
        <span className={styles.hint}>or choose a local folder instead of typing its path</span>
      </div>
    </div>
  );
}
