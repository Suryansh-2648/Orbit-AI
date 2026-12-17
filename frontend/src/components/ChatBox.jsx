import { useEffect, useRef } from 'react';
import { Send, Sparkles, Paperclip, Loader2 } from 'lucide-react';
import MessageBubble, { TypingIndicator } from './MessageBubble';
import StarBorder from './reactbits/StarBorder';
import Magnet from './reactbits/Magnet';

const QUICK_PROMPTS = [
  { label: 'RAG: Big-O & ACID', text: 'Explain Big-O complexity and database ACID properties from my knowledge base.' },
  { label: 'Research: Web Search', text: 'Research the current state of WebAssembly in serverless computing.' },
  { label: 'Task: Save Note', text: 'Save a note: Review Coffman deadlock conditions before Monday quiz.' },
  { label: 'Task: Export PDF', text: 'Summarize our session and export a PDF report.' },
];

export default function ChatBox({
  messages,
  input,
  setInput,
  onSend,
  onUploadFile,
  isProcessing,
  isUploading,
}) {
  const endRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isProcessing, isUploading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isProcessing || isUploading) return;
    onSend(input.trim());
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file && onUploadFile) {
      onUploadFile(file);
    }
    e.target.value = '';
  };

  return (
    <div className="flex flex-col h-full rounded-2xl border border-slate-800/80 bg-slate-950/65 backdrop-blur-xl overflow-hidden">
      {/* Chat Header */}
      <div className="px-5 py-3.5 border-b border-slate-800/80 flex items-center justify-between bg-slate-900/40">
        <div>
          <h2 className="text-sm font-display font-semibold text-white">
            Orbit Command Console
          </h2>
          <p className="text-xs text-slate-400">
            Ask anything — the Core Router dispatches your request to Knowledge, Research, or Task.
          </p>
        </div>
        <div className="hidden sm:flex items-center gap-1.5 text-xs font-mono text-indigo-300 bg-indigo-500/10 border border-indigo-500/30 px-2.5 py-1 rounded-full">
          <Sparkles className="w-3.5 h-3.5" />
          llama-3.1-8b-instant
        </div>
      </div>

      {/* Messages Feed */}
      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto py-8">
            <div className="w-12 h-12 rounded-2xl bg-indigo-500/15 border border-indigo-400/30 flex items-center justify-center mb-4">
              <Sparkles className="w-6 h-6 text-indigo-400" />
            </div>
            <h3 className="text-lg font-display font-semibold text-white mb-2">
              One core. Many agents.
            </h3>
            <p className="text-sm text-slate-400 mb-6">
              Ask about your study docs, upload a PDF to get an instant summary &amp; Q&amp;A, run live web research, save notes, or export a PDF report.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full">
              {QUICK_PROMPTS.map((qp) => (
                <button
                  key={qp.label}
                  type="button"
                  onClick={() => onSend(qp.text)}
                  className="text-left p-3 rounded-xl border border-slate-800 bg-slate-900/60 hover:border-indigo-500/50 hover:bg-slate-900 transition cursor-pointer"
                >
                  <div className="text-xs font-semibold text-indigo-300 mb-0.5">
                    {qp.label}
                  </div>
                  <div className="text-xs text-slate-400 line-clamp-2">
                    {qp.text}
                  </div>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, index) => (
            <MessageBubble key={msg.id || index} message={msg} />
          ))
        )}

        {(isProcessing || isUploading) && <TypingIndicator />}
        <div ref={endRef} />
      </div>

      {/* Quick Chips + Composer */}
      <div className="p-4 border-t border-slate-800/80 bg-slate-900/40 space-y-2.5">
        {messages.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((qp) => (
              <button
                key={qp.label}
                type="button"
                disabled={isProcessing || isUploading}
                onClick={() => setInput(qp.text)}
                className="text-[11px] px-2.5 py-1 rounded-full border border-slate-800 bg-slate-900/80 text-slate-300 hover:border-indigo-500/50 hover:text-white transition cursor-pointer disabled:opacity-50"
              >
                {qp.label}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex items-center gap-2.5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt,.md"
            onChange={handleFileChange}
            className="hidden"
          />

          <button
            type="button"
            disabled={isProcessing || isUploading}
            onClick={() => fileInputRef.current?.click()}
            title="Upload a PDF, TXT, or MD file to read and summarize"
            className="px-3.5 py-3 rounded-xl border border-slate-800 bg-slate-900/90 text-cyan-300 hover:border-cyan-500/60 hover:bg-slate-900 transition flex items-center gap-1.5 text-xs font-medium cursor-pointer disabled:opacity-50 shrink-0"
          >
            {isUploading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Paperclip className="w-4 h-4" />
            )}
            <span className="hidden sm:inline">
              {isUploading ? 'Reading...' : 'Upload PDF'}
            </span>
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isProcessing || isUploading}
            placeholder="Ask Orbit, or upload a PDF to summarize and ask questions about it..."
            className="flex-1 px-4 py-3 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500/70 transition disabled:opacity-60"
          />

          <Magnet padding={30} magnetStrength={5} disabled={isProcessing || isUploading}>
            <StarBorder
              type="submit"
              disabled={isProcessing || isUploading || !input.trim()}
              color="#818cf8"
              speed="4s"
              className="cursor-pointer disabled:opacity-50"
              innerClassName="px-4 py-3 flex items-center gap-2 text-sm font-medium hover:bg-slate-900 transition"
            >
              <Send className="w-4 h-4 text-indigo-300" />
              <span className="hidden sm:inline">Send</span>
            </StarBorder>
          </Magnet>
        </form>
      </div>
    </div>
  );
}
