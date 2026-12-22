import React, { useState } from 'react';
import { X, Lock, User, Mail, Sparkles, Briefcase, Home } from 'lucide-react';

export default function AuthModal({ isOpen, onClose, onLogin, onRegister }) {
  const [isRegister, setIsRegister] = useState(false);
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [userType, setUserType] = useState('home');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      if (isRegister) {
        await onRegister({ username, email, full_name: fullName, password, user_type: userType });
      } else {
        await onLogin({ username, password });
      }
      onClose();
    } catch (err) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoLogin = async () => {
    setError('');
    setLoading(true);
    try {
      await onLogin({ username: 'demo_user', password: 'demopassword123' });
      onClose();
    } catch (err) {
      // If demo user doesn't exist, auto register
      try {
        await onRegister({ 
          username: 'demo_user', 
          email: 'demo@vizzychat.ai', 
          full_name: 'Demo Creator', 
          password: 'demopassword123', 
          user_type: 'home' 
        });
        onClose();
      } catch (regErr) {
        setError(regErr.message || 'Demo login failed');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div 
        className="glass-panel" 
        onClick={(e) => e.stopPropagation()}
        style={{ width: '430px', padding: '28px', background: 'var(--bg-secondary)', borderRadius: 'var(--radius-xl)', borderTop: '4px solid var(--accent-purple)' }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Sparkles size={20} style={{ color: 'var(--accent-purple)' }} />
            <h3 style={{ fontFamily: 'var(--font-display)', fontSize: '1.25rem', fontWeight: 800, color: 'var(--text-primary)' }}>
              {isRegister ? 'Create Vizzy Account' : 'Welcome Back'}
            </h3>
          </div>
          <button className="icon-btn" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        {error && (
          <div style={{ padding: '10px 14px', background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.28)', borderRadius: 'var(--radius-md)', color: '#dc2626', fontSize: '0.82rem', fontWeight: 600, marginBottom: '16px' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
            <div>
              <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>
                Username
              </label>
              <div style={{ position: 'relative' }}>
                <input 
                  type="text"
                  required
                  className="prompt-textarea"
                  style={{ height: '42px', paddingLeft: '36px' }}
                  placeholder="Enter username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
                <User size={16} style={{ position: 'absolute', left: '12px', top: '13px', color: 'var(--text-muted)' }} />
              </div>
            </div>

            {isRegister && (
              <>
                <div>
                  <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>
                    Email Address
                  </label>
                  <div style={{ position: 'relative' }}>
                    <input 
                      type="email"
                      required
                      className="prompt-textarea"
                      style={{ height: '42px', paddingLeft: '36px' }}
                      placeholder="name@example.com"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                    />
                    <Mail size={16} style={{ position: 'absolute', left: '12px', top: '13px', color: 'var(--text-muted)' }} />
                  </div>
                </div>

                <div>
                  <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>
                    Full Name
                  </label>
                  <input 
                    type="text"
                    className="prompt-textarea"
                    style={{ height: '42px' }}
                    placeholder="John Doe"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>

                <div>
                  <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'block', marginBottom: '6px' }}>
                    Primary Mode
                  </label>
                  <div className="mode-toggle" style={{ width: '100%' }}>
                    <button 
                      type="button"
                      className={`mode-btn ${userType === 'home' ? 'active' : ''}`}
                      onClick={() => setUserType('home')}
                      style={{ flex: 1, justifyContent: 'center' }}
                    >
                      <Home size={14} /> Home
                    </button>
                    <button 
                      type="button"
                      className={`mode-btn ${userType === 'business' ? 'active' : ''}`}
                      onClick={() => setUserType('business')}
                      style={{ flex: 1, justifyContent: 'center' }}
                    >
                      <Briefcase size={14} /> Business
                    </button>
                  </div>
                </div>
              </>
            )}

            <div>
              <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>
                Password
              </label>
              <div style={{ position: 'relative' }}>
                <input 
                  type="password"
                  required
                  className="prompt-textarea"
                  style={{ height: '42px', paddingLeft: '36px' }}
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <Lock size={16} style={{ position: 'absolute', left: '12px', top: '13px', color: 'var(--text-muted)' }} />
              </div>
            </div>

            <button type="submit" className="btn btn-primary" style={{ marginTop: '8px', height: '44px' }} disabled={loading}>
              {loading ? 'Authenticating...' : isRegister ? 'Create Account' : 'Sign In'}
            </button>
          </div>
        </form>

        <div style={{ margin: '16px 0', textAlign: 'center', position: 'relative' }}>
          <hr style={{ borderColor: 'var(--border-color)' }} />
          <span style={{ position: 'absolute', top: '-10px', left: '50%', transform: 'translateX(-50%)', background: 'var(--bg-secondary)', padding: '0 10px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            OR
          </span>
        </div>

        <button className="btn btn-magic" onClick={handleDemoLogin} style={{ width: '100%', marginBottom: '16px' }}>
          <Sparkles size={16} />
          <span>⚡ Quick Demo Instant Sign In</span>
        </button>

        <div style={{ textAlign: 'center', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
          {isRegister ? 'Already have an account?' : "Don't have an account?"}{' '}
          <button 
            type="button"
            onClick={() => { setIsRegister(!isRegister); setError(''); }}
            style={{ background: 'transparent', border: 'none', color: 'var(--accent-purple)', fontWeight: 600, cursor: 'pointer' }}
          >
            {isRegister ? 'Sign In' : 'Register Now'}
          </button>
        </div>
      </div>
    </div>
  );
}
