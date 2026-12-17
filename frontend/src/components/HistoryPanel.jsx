import { useState } from 'react';
import { History, BookOpen, Globe, CheckSquare, Tag } from 'lucide-react';
import SpotlightCard from './reactbits/SpotlightCard';

const AGENT_COLORS = {
  knowledge: 'text-cyan-300 bg-cyan-500/15 border-cyan-500/30',
  research: 'text-violet-300 bg-violet-500/15 border-violet-500/30',
  task: 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30',
};

const AGENT_ICONS = {
  knowledge: BookOpen,
  research: Globe,
  task: CheckSquare,
};

export default function HistoryPanel({ historyItems, onSelectHistoryItem }) {
  const [filter, setFilter] = useState('all');

  const filtered = historyItems.filter((item) => {
    if (filter === 'all') return true;
    if (filter === 'notes') return item.tag === 'note' || item.tag === 'reminder';
    return item.routed_agent === filter;
  });

  return (
    <SpotlightCard
      className="p-4 flex flex-col h-full min-h-[260px] border-slate-800/90 bg-slate-950/75"
      spotlightColor="rgba(56, 189, 248, 0.14)"
    >
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-slate-300" />
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Persistent Memory
          </h3>
        </div>
        <span className="text-[11px] font-mono text-slate-400">
          {filtered.length} entries
        </span>
      </div>

      {/* Filter Pills */}
      <div className="flex flex-wrap gap-1.5 mb-3">
        {[
          { id: 'all', label: 'All' },
          { id: 'knowledge', label: 'Knowledge' },
          { id: 'research', label: 'Research' },
          { id: 'task', label: 'Task' },
          { id: 'notes', label: 'Notes' },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setFilter(tab.id)}
            className={`text-[11px] px-2.5 py-0.5 rounded-full border transition cursor-pointer ${
              filter === tab.id
                ? 'bg-indigo-500/20 text-indigo-200 border-indigo-400/50'
                : 'bg-slate-900/70 text-slate-400 border-slate-800 hover:text-slate-200'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* History List */}
      <div className="flex-1 overflow-y-auto space-y-2 pr-1 max-h-72 lg:max-h-none">
        {filtered.length === 0 ? (
          <div className="text-xs text-slate-500 text-center py-8">
            No conversations yet. Send a message to start building your Orbit history.
          </div>
        ) : (
          filtered.map((item) => {
            const Icon = AGENT_ICONS[item.routed_agent] || BookOpen;
            const badgeClass =
              AGENT_COLORS[item.routed_agent] || AGENT_COLORS.knowledge;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectHistoryItem?.(item)}
                className="w-full text-left p-2.5 rounded-xl border border-slate-800/80 bg-slate-900/65 hover:border-slate-600/80 hover:bg-slate-900 transition cursor-pointer group"
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span
                    className={`inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full border ${badgeClass}`}
                  >
                    <Icon className="w-2.5 h-2.5" />
                    {item.routed_agent}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {item.tag && (
                      <span className="inline-flex items-center gap-0.5 text-[10px] font-mono text-amber-300">
                        <Tag className="w-2.5 h-2.5" />
                        {item.tag}
                      </span>
                    )}
                    <span className="text-[10px] font-mono text-slate-500">
                      {new Date(item.created_at).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </span>
                  </div>
                </div>
                <p className="text-xs text-slate-200 line-clamp-2 group-hover:text-white">
                  {item.query}
                </p>
              </button>
            );
          })
        )}
      </div>
    </SpotlightCard>
  );
}
