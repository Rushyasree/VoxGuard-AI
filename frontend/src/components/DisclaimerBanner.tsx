import React from 'react';
import { Info } from 'lucide-react';

interface DisclaimerBannerProps {
  disclaimer?: string | null;
}

const DEFAULT_PROTOTYPE_NOTE =
  'PROTOTYPE DISCLAIMER: VoxGuard AI uses configurable demonstration rules and is not a certified compliance system. Absence of a detected violation does not prove safety or regulatory compliance.';

export const DisclaimerBanner: React.FC<DisclaimerBannerProps> = ({ disclaimer }) => {
  return (
    <div className="flex items-start gap-2.5 rounded-md border border-[#E5E3DC] bg-[#FAF9F6] px-4 py-3 text-[12px] leading-relaxed text-[#555C57]">
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#5C7C68]" />
      <span>{disclaimer || DEFAULT_PROTOTYPE_NOTE}</span>
    </div>
  );
};
