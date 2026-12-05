import React from 'react';
import {
  CheckOutcome,
  OverallAuditOutcome,
  RuleSeverity,
} from '../types/compliance';

export const OverallOutcomeBadge: React.FC<{ outcome: OverallAuditOutcome }> = ({
  outcome,
}) => {
  const styles: Record<OverallAuditOutcome, string> = {
    no_violation_detected: 'border-[#C8DACD] bg-[#F1F6F2] text-[#355440]',
    violation_detected: 'border-[#E7C6C0] bg-[#FDF3F1] text-[#963C30]',
    indeterminate: 'border-[#E6D5B3] bg-[#FBF7EE] text-[#846123]',
  };

  const labels: Record<OverallAuditOutcome, string> = {
    no_violation_detected: 'No Violation Detected',
    violation_detected: 'Violation Detected',
    indeterminate: 'Indeterminate',
  };

  const dots: Record<OverallAuditOutcome, string> = {
    no_violation_detected: 'bg-[#4E7A5D]',
    violation_detected: 'bg-[#B84A39]',
    indeterminate: 'bg-[#B0843B]',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded border px-2 py-0.5 text-[11.5px] font-medium ${styles[outcome]}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dots[outcome]}`} />
      {labels[outcome]}
    </span>
  );
};

export const CheckOutcomeBadge: React.FC<{ outcome: CheckOutcome }> = ({ outcome }) => {
  const styles: Record<CheckOutcome, string> = {
    not_detected: 'border-[#C8DACD] bg-[#F1F6F2] text-[#355440]',
    detected: 'border-[#E7C6C0] bg-[#FDF3F1] text-[#963C30]',
    indeterminate: 'border-[#E6D5B3] bg-[#FBF7EE] text-[#846123]',
  };

  const labels: Record<CheckOutcome, string> = {
    not_detected: 'Not Detected',
    detected: 'Detected',
    indeterminate: 'Indeterminate',
  };

  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded border px-2 py-0.5 text-[11px] font-medium ${styles[outcome]}`}
    >
      {labels[outcome]}
    </span>
  );
};

export const SeverityBadge: React.FC<{ severity: RuleSeverity }> = ({ severity }) => {
  const styles: Record<RuleSeverity, string> = {
    critical: 'border-[#E7C6C0] bg-[#FDF3F1] text-[#963C30]',
    high: 'border-[#E6D5B3] bg-[#FBF7EE] text-[#846123]',
    medium: 'border-[#D9DDD9] bg-[#F4F5F3] text-[#4C534E]',
  };

  const labels: Record<RuleSeverity, string> = {
    critical: 'Critical',
    high: 'High',
    medium: 'Medium',
  };

  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${styles[severity]}`}
    >
      {labels[severity]}
    </span>
  );
};
