import type { OnboardingData, StandardOption } from '@/types';
import { Icon, type IconName } from '@/components/icons/Icon';
import { RadioCard } from '@/components/ui';
import type { Errors } from '../onboardingReducer';
import styles from '../Onboarding.module.css';

const ICON: Record<StandardOption['kind'], IconName> = { security: 'shield', coding: 'file', architecture: 'layers', testing: 'checkCircle' };

interface Props {
  data: OnboardingData;
  errors: Errors;
  options: StandardOption[];
  onChange: (patch: Partial<OnboardingData>) => void;
}

export function ApplyStandardsStep({ data, errors, options, onChange }: Props) {
  return (
    <div className={styles.formStack}>
      <div>
        <h2 className={styles.sectionTitle}>3. Apply Organizational Standards</h2>
        <p className={styles.sectionSub}>Select the version of organizational standards to apply to this project.</p>
      </div>
      <fieldset className={styles.optionGroup}>
        <legend className={styles.optionLegend}>Organizational Standards Version</legend>
        {options.map((opt) => (
          <RadioCard
            key={opt.id}
            name="standard"
            value={opt.id}
            checked={data.standardId === opt.id}
            onChange={(standardId) => onChange({ standardId })}
            title={opt.name}
            description={opt.description}
            footer={
              <>
                <span className={styles.pill}>
                  <Icon name={ICON[opt.kind]} size={15} /> {opt.tag}
                </span>
                <span className={styles.pill}>
                  <Icon name="calendar" size={15} /> Version {opt.version}
                </span>
              </>
            }
          />
        ))}
        {errors.standardId && (
          <p className={styles.error} role="alert">
            {errors.standardId}
          </p>
        )}
      </fieldset>
    </div>
  );
}
