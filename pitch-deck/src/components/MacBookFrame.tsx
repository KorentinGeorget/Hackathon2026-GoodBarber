import type { ReactNode } from "react";

interface Props {
  children: ReactNode;
  accentRing?: string;
}

/**
 * Realistic space-grey / silver aluminum MacBook Pro frame with subtle camera notch,
 * metallic outer bezel, sculpted lower chassis lip with thumb cutout, and studio shadow.
 */
export function MacBookFrame({ children, accentRing = "ring-white/20" }: Props) {
  return (
    <div className="relative w-full select-none">
      {/* Upper display lid */}
      <div
        className={`relative rounded-t-[24px] rounded-b-[12px] bg-gradient-to-b from-[#2B333E] via-[#12171E] to-[#0D1117] p-[11px] pb-[14px] shadow-[0_36px_95px_rgba(20,30,43,0.34)] ring-1 ${accentRing}`}
      >
        {/* Subtle camera notch */}
        <div className="pointer-events-none absolute top-[11px] left-1/2 -translate-x-1/2 z-20 h-[13px] w-[88px] rounded-b-[9px] bg-[#0D1117] flex items-center justify-center">
          <span className="h-[4px] w-[4px] rounded-full bg-[#243447] ring-1 ring-white/10" />
        </div>

        {/* Display panel */}
        <div className="relative overflow-hidden rounded-[13px] bg-[#141E2B]">
          {children}
          {/* Subtle glass specular sheen */}
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-tr from-transparent via-white/[0.025] to-white/[0.07]" />
        </div>
      </div>

      {/* Sculpted aluminum lower deck + thumb cutout */}
      <div className="relative mx-auto -mt-[2px] h-[14px] w-[104%] -ml-[2%] rounded-b-[14px] rounded-t-[3px] bg-gradient-to-b from-[#E3E7EC] via-[#C6CDD6] to-[#9AA3AE] shadow-[0_14px_30px_rgba(20,30,43,0.22)]">
        <div className="mx-auto h-[5px] w-[112px] rounded-b-full bg-gradient-to-b from-[#8F98A3] to-[#B7C0CA]" />
      </div>
    </div>
  );
}
