import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogIn, Loader2 } from 'lucide-react';
import AuthLayout from '../components/AuthLayout';
import StarBorder from '../components/reactbits/StarBorder';
import Magnet from '../components/reactbits/Magnet';
import { authAPI } from '../api/client';

export default function Login() {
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
      const data = await authAPI.login(username.trim(), password);
      localStorage.setItem('orbit_token', data.access_token);
      localStorage.setItem('orbit_username', data.username);
      navigate('/dashboard');
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          'Login failed. Check your credentials and ensure the backend is running.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to access your persistent Orbit memory and specialist agents."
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
            placeholder="e.g. alex_scholar"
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
            placeholder="••••••••"
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition"
          />
        </div>

        <div className="pt-2">
          <Magnet padding={30} magnetStrength={6} className="w-full">
            <StarBorder
              type="submit"
              disabled={loading}
              color="#818cf8"
              speed="4s"
              className="w-full cursor-pointer disabled:opacity-60"
              innerClassName="w-full py-2.5 px-4 flex items-center justify-center gap-2 text-sm font-semibold hover:bg-slate-900 transition"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin text-indigo-300" />
              ) : (
                <LogIn className="w-4 h-4 text-indigo-300" />
              )}
              {loading ? 'Signing in...' : 'Sign In to Orbit'}
            </StarBorder>
          </Magnet>
        </div>
      </form>

      <p className="mt-5 text-center text-xs text-slate-400">
        New to Orbit?{' '}
        <Link
          to="/signup"
          className="text-indigo-400 hover:text-indigo-300 font-medium"
        >
          Create an account
        </Link>
      </p>
    </AuthLayout>
  );
}
