import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus, Loader2 } from 'lucide-react';
import AuthLayout from '../components/AuthLayout';
import StarBorder from '../components/reactbits/StarBorder';
import Magnet from '../components/reactbits/Magnet';
import { authAPI } from '../api/client';

export default function Signup() {
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await authAPI.signup(username.trim(), password);
      localStorage.setItem('orbit_token', data.access_token);
      localStorage.setItem('orbit_username', data.username);
      navigate('/dashboard');
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          'Signup failed. Choose a unique username (min 3 chars) and password (min 6 chars).'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title="Create your Orbit"
      subtitle="Register an account to persist conversations, notes, research logs, and exports."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/40 text-xs text-rose-300">
            {error}
          </div>
        )}

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Username
          </label>
          <input
            type="text"
            required
            minLength={3}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="min 3 characters"
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Password
          </label>
          <input
            type="password"
            required
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="min 6 characters"
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition"
          />
        </div>

        <div className="pt-2">
          <Magnet padding={30} magnetStrength={6} className="w-full">
            <StarBorder
              type="submit"
              disabled={loading}
              color="#22d3ee"
              speed="4s"
              className="w-full cursor-pointer disabled:opacity-60"
              innerClassName="w-full py-2.5 px-4 flex items-center justify-center gap-2 text-sm font-semibold hover:bg-slate-900 transition"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin text-cyan-300" />
              ) : (
                <UserPlus className="w-4 h-4 text-cyan-300" />
              )}
              {loading ? 'Creating account...' : 'Launch Orbit Workspace'}
            </StarBorder>
          </Magnet>
        </div>
      </form>

      <p className="mt-5 text-center text-xs text-slate-400">
        Already have an account?{' '}
        <Link
          to="/login"
          className="text-indigo-400 hover:text-indigo-300 font-medium"
        >
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
