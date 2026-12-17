import { motion } from 'motion/react';
import { BookOpen, Globe, CheckSquare, Sparkles } from 'lucide-react';
import Orb from './reactbits/Orb';
import SpotlightCard from './reactbits/SpotlightCard';
import ShinyText from './reactbits/ShinyText';

const SATELLITES = [
  {
    id: 'knowledge',
    label: 'Knowledge',
    subtitle: 'ChromaDB RAG',
    icon: BookOpen,
    hue: 185,
    color: '#22d3ee',
    borderActive: 'border-cyan-400/80 shadow-[0_0_24px_rgba(34,211,238,0.45)]',
    bgActive: 'bg-cyan-500/20 text-cyan-200',
    samplePrompt: 'What is the IMRaD structure and how does the PEEL method work?',
    // Top-left orbital coordinate
    positionClass: 'top-3 left-3 sm:top-4 sm:left-5',
  },
  {
    id: 'research',
    label: 'Research',
    subtitle: 'Plan · Act · Observe',
    icon: Globe,
    hue: 265,
    color: '#a78bfa',
    borderActive: 'border-violet-400/80 shadow-[0_0_24px_rgba(167,139,250,0.45)]',
    bgActive: 'bg-violet-500/20 text-violet-200',
    samplePrompt: 'Research the latest breakthroughs in solid-state batteries in 2025.',
    // Top-right orbital coordinate
    positionClass: 'top-3 right-3 sm:top-4 sm:right-5',
  },
  {
    id: 'task',
    label: 'Task',
    subtitle: 'Notes & PDF Export',
    icon: CheckSquare,
    hue: 145,
    color: '#34d399',
    borderActive: 'border-emerald-400/80 shadow-[0_0_24px_rgba(52,211,153,0.45)]',
    bgActive: 'bg-emerald-500/20 text-emerald-200',
    samplePrompt: 'Summarize our conversation and export a PDF report.',
    // Bottom-center orbital coordinate
    positionClass: 'bottom-3 left-1/2 -translate-x-1/2',
  },
];

export default function OrbitVisual({
  activeAgent,
  isProcessing,
  routeReason,
  onSelectSample,
}) {
  const activeMeta = SATELLITES.find((s) => s.id === activeAgent);
  const coreHue = activeMeta ? activeMeta.hue : 230;

  return (
    <SpotlightCard
      className="p-4 border-slate-800/90 bg-slate-950/75"
      spotlightColor="rgba(129, 140, 248, 0.18)"
    >
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-indigo-400" />
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Live Orbital Telemetry
          </span>
        </div>
        <span className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-slate-700/80 bg-slate-900/90 text-slate-300">
          {isProcessing ? (
            <ShinyText text="Routing..." speed={2} className="text-indigo-300" />
          ) : activeMeta ? (
            <span style={{ color: activeMeta.color }}>
              Active: {activeMeta.label}
            </span>
          ) : (
            'Standby'
          )}
        </span>
      </div>

      {/* Orbital Diagram Canvas */}
      <div className="relative h-64 w-full rounded-xl bg-[#04060d]/90 border border-slate-800/70 overflow-hidden flex items-center justify-center">
        {/* Concentric Orbital Rings */}
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: isProcessing ? 8 : 28, repeat: Infinity, ease: 'linear' }}
          className="absolute w-48 h-48 rounded-full border border-dashed border-indigo-500/25 pointer-events-none"
        />
        <motion.div
          animate={{ rotate: -360 }}
          transition={{ duration: isProcessing ? 12 : 40, repeat: Infinity, ease: 'linear' }}
          className="absolute w-60 h-60 rounded-full border border-slate-700/30 pointer-events-none"
        />

        {/* Animated Signal Pulse toward active satellite */}
        {activeAgent && (
          <motion.div
            key={activeAgent}
            initial={{ scale: 0.7, opacity: 0.8 }}
            animate={{ scale: 1.5, opacity: 0 }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeOut' }}
            className="absolute w-24 h-24 rounded-full pointer-events-none"
            style={{
              border: `2px solid ${activeMeta?.color || '#818cf8'}`,
            }}
          />
        )}

        {/* Central Core Router (React Bits Orb) */}
        <div className="relative w-28 h-28 flex items-center justify-center">
          <Orb
            hue={coreHue}
            hoverIntensity={0.35}
            rotateOnHover
            forceHoverState={isProcessing}
          />
          <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none text-center">
            <span className="text-[10px] font-mono uppercase tracking-widest text-indigo-200/80">
              Core
            </span>
            <span className="text-xs font-display font-bold text-white tracking-tight">
              Router
            </span>
          </div>
        </div>

        {/* 3 Orbiting Satellite Nodes */}
        {SATELLITES.map((sat) => {
          const Icon = sat.icon;
          const isActive = activeAgent === sat.id;

          return (
            <motion.button
              key={sat.id}
              type="button"
              onClick={() => onSelectSample?.(sat.samplePrompt)}
              title={`Try ${sat.label} Satellite: "${sat.samplePrompt}"`}
              animate={
                isActive
                  ? { scale: [1, 1.07, 1], y: [0, -2, 0] }
                  : { scale: 1, y: 0 }
              }
              transition={
                isActive
                  ? { duration: 2, repeat: Infinity, ease: 'easeInOut' }
                  : { duration: 0.3 }
              }
              className={`absolute ${sat.positionClass} group flex items-center gap-2 px-2.5 py-1.5 rounded-xl border backdrop-blur-md transition-all cursor-pointer ${
                isActive
                  ? `${sat.borderActive} ${sat.bgActive}`
                  : 'border-slate-700/70 bg-slate-900/85 text-slate-300 hover:border-slate-500 hover:bg-slate-800/90'
              }`}
            >
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{
                  backgroundColor: isActive ? sat.color : '#475569',
                  boxShadow: isActive ? `0 0 10px ${sat.color}` : 'none',
                }}
              />
              <Icon className="w-3.5 h-3.5 shrink-0" />
              <div className="text-left leading-tight">
                <div className="text-xs font-semibold">{sat.label}</div>
                <div className="text-[10px] opacity-75">{sat.subtitle}</div>
              </div>
            </motion.button>
          );
        })}
      </div>

      {/* Routing Reason Banner */}
      <div className="mt-3 px-3 py-2 rounded-lg bg-slate-900/80 border border-slate-800/80 text-xs text-slate-300 min-h-[42px] flex items-center">
        {isProcessing ? (
          <span className="text-indigo-300">
            Analyzing intent with <code className="text-indigo-200">llama-3.1-8b-instant</code>...
          </span>
        ) : routeReason ? (
          <span>
            <strong className="text-slate-100">Route rationale:</strong>{' '}
            {routeReason}
          </span>
        ) : (
          <span className="text-slate-400">
            Click any satellite above to load a sample prompt, or ask anything in chat.
          </span>
        )}
      </div>
    </SpotlightCard>
  );
}
