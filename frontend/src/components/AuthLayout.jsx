import { BookOpen, Globe, CheckSquare, Orbit as OrbitIcon } from 'lucide-react';
import Aurora from './reactbits/Aurora';
import BlurText from './reactbits/BlurText';
import ShinyText from './reactbits/ShinyText';
import SpotlightCard from './reactbits/SpotlightCard';
import AnimatedContent from './reactbits/AnimatedContent';

const CAPABILITIES = [
  {
    icon: BookOpen,
    title: 'Knowledge Satellite',
    desc: 'ChromaDB RAG over your academic & study docs',
    color: 'text-cyan-300',
  },
  {
    icon: Globe,
    title: 'Research Satellite',
    desc: 'Plan · Act · Observe · Synthesize live web reports',
    color: 'text-violet-300',
  },
  {
    icon: CheckSquare,
    title: 'Task Satellite',
    desc: 'Persistent notes, reminders & PDF/MD exports',
    color: 'text-emerald-300',
  },
];

export default function AuthLayout({ title, subtitle, children }) {
  return (
    <div className="relative min-h-screen w-full overflow-hidden bg-[#05070e] flex items-center justify-center px-4 py-10">
      {/* React Bits Animated Aurora Background */}
      <div className="fixed inset-0 z-0 opacity-85">
        <Aurora
          colorStops={['#4f46e5', '#0ea5e9', '#9333ea']}
          amplitude={1.1}
          blend={0.6}
          speed={0.75}
        />
      </div>

      {/* Subtle grid overlay */}
      <div
        className="fixed inset-0 z-0 pointer-events-none opacity-20"
        style={{
          backgroundImage:
            'radial-gradient(rgba(148,163,184,0.22) 1px, transparent 1px)',
          backgroundSize: '28px 28px',
        }}
      />

      <div className="relative z-10 w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        {/* Left Hero Column */}
        <AnimatedContent
          className="lg:col-span-7 space-y-6"
          distance={20}
          duration={0.5}
        >
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-indigo-500/35 bg-indigo-500/10 text-xs font-mono text-indigo-300">
            <OrbitIcon className="w-3.5 h-3.5" />
            MULTI-AGENT PERSONAL SUPER-ASSISTANT
          </div>

          <div className="space-y-2">
            <BlurText
              text="Orbit"
              delay={90}
              animateBy="letters"
              className="text-5xl sm:text-6xl font-display font-bold tracking-tight text-white"
            />
            <div className="text-base sm:text-lg text-slate-300 max-w-xl leading-relaxed">
              <ShinyText
                text="One core. Many agents. Orbit routes every request to the specialist best suited to handle it."
                speed={4.5}
                className="text-slate-200 font-medium"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            {CAPABILITIES.map((cap) => {
              const Icon = cap.icon;
              return (
                <SpotlightCard
                  key={cap.title}
                  className="p-3.5 border-slate-800/80 bg-slate-900/55"
                  spotlightColor="rgba(99, 102, 241, 0.16)"
                >
                  <Icon className={`w-4 h-4 ${cap.color} mb-2`} />
                  <div className="text-xs font-semibold text-white mb-0.5">
                    {cap.title}
                  </div>
                  <div className="text-[11px] text-slate-400 leading-snug">
                    {cap.desc}
                  </div>
                </SpotlightCard>
              );
            })}
          </div>
        </AnimatedContent>

        {/* Right Auth Form Card */}
        <AnimatedContent
          className="lg:col-span-5"
          distance={24}
          duration={0.55}
          delay={0.08}
        >
          <SpotlightCard
            className="p-6 sm:p-8 border-slate-800/90 bg-slate-950/80 shadow-2xl"
            spotlightColor="rgba(129, 140, 248, 0.22)"
          >
            <div className="mb-6">
              <h2 className="text-2xl font-display font-bold text-white">
                {title}
              </h2>
              <p className="text-sm text-slate-400 mt-1">{subtitle}</p>
            </div>
            {children}
          </SpotlightCard>
        </AnimatedContent>
      </div>
    </div>
  );
}
