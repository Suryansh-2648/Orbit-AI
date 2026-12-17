import { useState } from 'react';
import { motion } from 'motion/react';
import ReactMarkdown from 'react-markdown';
import {
  BookOpen,
  Globe,
  CheckSquare,
  User as UserIcon,
  ChevronDown,
  ChevronUp,
  Download,
  Tag,
} from 'lucide-react';
import SpotlightCard from './reactbits/SpotlightCard';
import ShinyText from './reactbits/ShinyText';
import { API_BASE_URL } from '../api/client';

const AGENT_BADGES = {
  knowledge: {
    label: 'Knowledge Satellite',
    icon: BookOpen,
    pillClass: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
    spotlight: 'rgba(34, 211, 238, 0.14)',
  },
  research: {
    label: 'Research Satellite',
    icon: Globe,
    pillClass: 'bg-violet-500/15 text-violet-300 border-violet-500/40',
    spotlight: 'rgba(167, 139, 250, 0.14)',
  },
  task: {
    label: 'Task Satellite',
    icon: CheckSquare,
    pillClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    spotlight: 'rgba(52, 211, 153, 0.14)',
  },
};

export function TypingIndicator() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex items-start gap-3 max-w-2xl"
    >
      <div className="w-8 h-8 rounded-full bg-indigo-500/20 border border-indigo-400/40 flex items-center justify-center shrink-0">
        <span className="w-2.5 h-2.5 rounded-full bg-indigo-400 animate-ping" />
      </div>
      <div className="px-4 py-3 rounded-2xl rounded-tl-sm border border-slate-800 bg-slate-900/80 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1">
            {[0, 1, 2].map((i) => (
              <motion.span
                key={i}
                animate={{ y: [0, -5, 0], opacity: [0.4, 1, 0.4] }}
                transition={{
                  duration: 0.9,
                  repeat: Infinity,
                  delay: i * 0.18,
                }}
                className="w-2 h-2 rounded-full bg-indigo-400"
              />
            ))}
          </div>
          <ShinyText
            text="Core Router classifying & delegating to specialist..."
            speed={2.5}
            className="text-xs font-medium text-slate-300"
          />
        </div>
      </div>
    </motion.div>
  );
}

export default function MessageBubble({ message }) {
  const [showSteps, setShowSteps] = useState(false);

  if (message.role === 'user') {
    return (
      <motion.div
        initial={{ opacity: 0, y: 10, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.28 }}
        className="flex justify-end items-start gap-2.5"
      >
        <div className="max-w-xl px-4 py-3 rounded-2xl rounded-tr-sm bg-indigo-600/90 text-white text-sm shadow-lg shadow-indigo-950/40 border border-indigo-400/30">
          {message.content}
        </div>
        <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0">
          <UserIcon className="w-4 h-4 text-slate-300" />
        </div>
      </motion.div>
    );
  }

  const badge = AGENT_BADGES[message.agent] || AGENT_BADGES.knowledge;
  const AgentIcon = badge.icon;

  // Detect any /exports/... URL in exportUrl or markdown response
  const exportMatch =
    message.exportUrl ||
    (message.content && message.content.match(/\/exports\/[^\s)]+\.pdf/)?.[0]);

  return (
    <motion.div
      initial={{ opacity: 0, y: 14, scale: 0.99 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      className="flex items-start gap-3 max-w-3xl"
    >
      <div className="w-8 h-8 rounded-full bg-slate-900 border border-slate-700/80 flex items-center justify-center shrink-0 mt-1">
        <AgentIcon className="w-4 h-4 text-slate-200" />
      </div>

      <SpotlightCard
        className="flex-1 p-4 rounded-2xl rounded-tl-sm border-slate-800/90 bg-slate-900/75"
        spotlightColor={badge.spotlight}
      >
        {/* Agent & Tag Metadata Header */}
        <div className="flex flex-wrap items-center gap-2 mb-2.5">
          <span
            className={`inline-flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${badge.pillClass}`}
          >
            <AgentIcon className="w-3 h-3" />
            {badge.label}
          </span>

          {message.tag && (
            <span className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-300 border border-amber-500/30">
              <Tag className="w-3 h-3" />
              {message.tag}
            </span>
          )}

          {message.reason && (
            <span className="text-[11px] text-slate-400 truncate max-w-md">
              {message.reason}
            </span>
          )}
        </div>

        {/* Markdown Body */}
        <div className="prose prose-invert prose-sm max-w-none text-slate-200 prose-headings:font-display prose-headings:text-white prose-a:text-indigo-400 prose-code:text-cyan-300 prose-code:bg-slate-950/70 prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded">
          <ReactMarkdown
            components={{
              a: ({ href, children, ...props }) => {
                const resolvedHref =
                  href && href.startsWith('/exports/')
                    ? `${API_BASE_URL}${href}`
                    : href;
                return (
                  <a
                    href={resolvedHref}
                    target="_blank"
                    rel="noopener noreferrer"
                    {...props}
                  >
                    {children}
                  </a>
                );
              },
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>

        {/* PDF Download Action Button if export exists */}
        {exportMatch && (
          <div className="mt-3 pt-3 border-t border-slate-800/80 flex flex-wrap gap-2">
            <a
              href={`${API_BASE_URL}${exportMatch}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/25 transition"
            >
              <Download className="w-3.5 h-3.5" />
              Download PDF Report
            </a>
          </div>
        )}

        {/* Collapsible Agent Execution Steps (Research Loop) */}
        {message.steps && message.steps.length > 0 && (
          <div className="mt-3 pt-2.5 border-t border-slate-800/80">
            <button
              type="button"
              onClick={() => setShowSteps((prev) => !prev)}
              className="flex items-center gap-1.5 text-xs font-mono text-violet-300 hover:text-violet-200 transition cursor-pointer"
            >
              {showSteps ? (
                <ChevronUp className="w-3.5 h-3.5" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5" />
              )}
              {showSteps ? 'Hide' : 'Inspect'} Agent Execution Trace ({message.steps.length} steps)
            </button>

            {showSteps && (
              <div className="mt-2 space-y-2">
                {message.steps.map((step, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800 text-xs"
                  >
                    <div className="font-mono font-semibold text-violet-300 mb-1">
                      [{step.step_type}]
                    </div>
                    <div className="text-slate-300 whitespace-pre-wrap leading-relaxed">
                      {step.content}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </SpotlightCard>
    </motion.div>
  );
}
