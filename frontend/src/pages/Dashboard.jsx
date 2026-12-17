import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut, Database, Orbit as OrbitIcon } from 'lucide-react';
import Aurora from '../components/reactbits/Aurora';
import AnimatedContent from '../components/reactbits/AnimatedContent';
import OrbitVisual from '../components/OrbitVisual';
import HistoryPanel from '../components/HistoryPanel';
import ChatBox from '../components/ChatBox';
import { chatAPI } from '../api/client';

export default function Dashboard() {
  const navigate = useNavigate();
  const username = localStorage.getItem('orbit_username') || 'Explorer';

  const [messages, setMessages] = useState([]);
  const [historyItems, setHistoryItems] = useState([]);
  const [indexedDocs, setIndexedDocs] = useState([]);
  const [input, setInput] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [activeAgent, setActiveAgent] = useState(null);
  const [routeReason, setRouteReason] = useState('');

  const loadInitialData = async () => {
    try {
      const [hist, health] = await Promise.all([
        chatAPI.getHistory(),
        chatAPI.getHealth().catch(() => ({ indexed_documents: [] })),
      ]);

      setHistoryItems(hist);
      setIndexedDocs(health.indexed_documents || []);

      // Populate chat feed chronologically from persisted history
      const chronological = [...hist].reverse();
      const restored = [];
      chronological.forEach((item) => {
        restored.push({
          id: `u-${item.id}`,
          role: 'user',
          content: item.query,
        });
        restored.push({
          id: `a-${item.id}`,
          role: 'assistant',
          agent: item.routed_agent,
          reason: item.route_reason,
          tag: item.tag,
          content: item.response,
          steps: item.steps || [],
        });
      });

      setMessages(restored);
      if (hist.length > 0) {
        setActiveAgent(hist[0].routed_agent);
        setRouteReason(hist[0].route_reason || '');
      }
    } catch {
      // Handled by Axios interceptor on 401
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  const handleSend = async (queryText) => {
    const trimmed = queryText.trim();
    if (!trimmed || isProcessing) return;

    const tempUserMsg = {
      id: `temp-u-${Date.now()}`,
      role: 'user',
      content: trimmed,
    };

    setMessages((prev) => [...prev, tempUserMsg]);
    setInput('');
    setIsProcessing(true);
    setRouteReason('');

    try {
      const res = await chatAPI.sendQuery(trimmed);

      setActiveAgent(res.agent_used);
      setRouteReason(res.reason || '');

      const assistantMsg = {
        id: `a-${res.conversation_id || Date.now()}`,
        role: 'assistant',
        agent: res.agent_used,
        reason: res.reason,
        tag: res.tag,
        exportUrl: res.export_url,
        content: res.response,
        steps: res.steps || [],
      };

      setMessages((prev) => [...prev, assistantMsg]);

      // Refresh history panel from Postgres
      const freshHistory = await chatAPI.getHistory();
      setHistoryItems(freshHistory);
    } catch (err) {
      const errorDetail =
        err.response?.data?.detail ||
        'Failed to reach Orbit Core API. Ensure the FastAPI server and PostgreSQL are running.';
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          agent: 'task',
          content: `**Connection Error:** ${errorDetail}`,
        },
      ]);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleUploadFile = async (file) => {
    if (!file || isProcessing || isUploading) return;

    setMessages((prev) => [
      ...prev,
      {
        id: `temp-upload-${Date.now()}`,
        role: 'user',
        content: `Uploaded document: ${file.name}`,
      },
    ]);
    setIsUploading(true);
    setActiveAgent('knowledge');
    setRouteReason(`Reading & indexing ${file.name} into the Knowledge Satellite...`);

    try {
      const res = await chatAPI.uploadDocument(file);
      setIndexedDocs(res.indexed_documents || []);
      setRouteReason(
        `Indexed ${res.filename} (${res.pages} page(s), ${res.chunks_indexed} chunks) and summarized its contents.`
      );
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${res.conversation_id || Date.now()}`,
          role: 'assistant',
          agent: 'knowledge',
          reason: `Indexed ${res.chunks_indexed} searchable chunks from ${res.filename}`,
          tag: 'upload',
          content: res.summary,
          steps: [],
        },
      ]);

      const freshHistory = await chatAPI.getHistory();
      setHistoryItems(freshHistory);
    } catch (err) {
      const errorDetail =
        err.response?.data?.detail ||
        'Could not upload or read this document. Make sure it is a text-based PDF, TXT, or MD file.';
      setMessages((prev) => [
        ...prev,
        {
          id: `err-up-${Date.now()}`,
          role: 'assistant',
          agent: 'knowledge',
          content: `**Upload Error:** ${errorDetail}`,
        },
      ]);
    } finally {
      setIsUploading(false);
    }
  };

  const handleSelectHistoryItem = (item) => {
    setActiveAgent(item.routed_agent);
    setRouteReason(item.route_reason || '');
    setMessages([
      { id: `hist-u-${item.id}`, role: 'user', content: item.query },
      {
        id: `hist-a-${item.id}`,
        role: 'assistant',
        agent: item.routed_agent,
        reason: item.route_reason,
        tag: item.tag,
        content: item.response,
        steps: item.steps || [],
      },
    ]);
  };

  const handleLogout = () => {
    localStorage.removeItem('orbit_token');
    localStorage.removeItem('orbit_username');
    navigate('/login');
  };

  return (
    <div className="relative min-h-screen lg:h-screen flex flex-col bg-[#05070e] overflow-x-hidden lg:overflow-hidden">
      {/* Subtle Ambient Aurora */}
      <div className="fixed inset-0 z-0 opacity-45 pointer-events-none">
        <Aurora
          colorStops={['#312e81', '#0f172a', '#1e1b4b']}
          amplitude={0.85}
          blend={0.65}
          speed={0.45}
        />
      </div>

      {/* Top Navbar */}
      <header className="relative z-10 border-b border-slate-800/80 bg-slate-950/75 backdrop-blur-xl px-4 sm:px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/25">
            <OrbitIcon className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-display font-bold text-white leading-tight">
              Orbit
            </h1>
            <p className="text-[11px] text-slate-400 hidden sm:block">
              One core. Many agents.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div
            title={
              indexedDocs.length > 0
                ? `Indexed docs: ${indexedDocs.join(', ')}`
                : 'No knowledge docs indexed'
            }
            className="hidden md:flex items-center gap-1.5 text-xs font-mono px-2.5 py-1 rounded-full bg-slate-900/90 border border-slate-800 text-cyan-300"
          >
            <Database className="w-3.5 h-3.5" />
            {indexedDocs.length} KB docs
          </div>

          <div className="text-xs px-3 py-1 rounded-full bg-slate-900/90 border border-slate-800 text-slate-300">
            Signed in as <strong className="text-white">{username}</strong>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-900/80 text-slate-300 hover:text-white hover:border-slate-700 transition cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </header>

      {/* Main Split Workspace */}
      <main className="relative z-10 flex-1 max-w-[1440px] w-full mx-auto p-4 sm:p-5 grid grid-cols-1 lg:grid-cols-12 gap-4 min-h-0">
        {/* Left Column: Orbit Visual + Persistent History */}
        <AnimatedContent
          className="lg:col-span-4 flex flex-col gap-4 min-h-0"
          distance={16}
          duration={0.4}
        >
          <OrbitVisual
            activeAgent={activeAgent}
            isProcessing={isProcessing || isUploading}
            routeReason={routeReason}
            onSelectSample={(prompt) => setInput(prompt)}
          />
          <div className="flex-1 min-h-0">
            <HistoryPanel
              historyItems={historyItems}
              onSelectHistoryItem={handleSelectHistoryItem}
            />
          </div>
        </AnimatedContent>

        {/* Right Column: Chat Console */}
        <AnimatedContent
          className="lg:col-span-8 min-h-[540px] lg:min-h-0 h-full"
          distance={16}
          duration={0.45}
          delay={0.05}
        >
          <ChatBox
            messages={messages}
            input={input}
            setInput={setInput}
            onSend={handleSend}
            onUploadFile={handleUploadFile}
            isProcessing={isProcessing}
            isUploading={isUploading}
          />
        </AnimatedContent>
      </main>
    </div>
  );
}
