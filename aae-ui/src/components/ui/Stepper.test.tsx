import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Stepper } from './Stepper';

const steps = [{ title: 'Details' }, { title: 'Repository' }, { title: 'Standards' }];

describe('Stepper', () => {
  it('marks the current step for assistive tech', () => {
    render(<Stepper steps={steps} current={1} />);
    expect(screen.getByText('Repository').closest('li')).toHaveAttribute('aria-current', 'step');
  });

  it('lets users jump back to completed steps only', () => {
    const onStepClick = vi.fn();
    render(<Stepper steps={steps} current={1} onStepClick={onStepClick} />);
    screen.getByRole('button', { name: /Details/ }).click();
    expect(onStepClick).toHaveBeenCalledWith(0);
    expect(screen.queryByRole('button', { name: /Standards/ })).not.toBeInTheDocument();
  });
});
