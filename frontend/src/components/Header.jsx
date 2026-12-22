import React from 'react';
import { Palette, Home, Briefcase, Sun, Moon, User, LogOut, Database, Sparkles } from 'lucide-react';

export default function Header({ 
  user, 
  userType, 
  setUserType, 
  theme, 
  setTheme, 
  onOpenAuth, 
  onLogout,
  dbConnected 
}) {
  return (
    <header className="header">
      <div className="brand">
        <div className="logo-icon">
          <Palette size={23} />
        </div>
        <div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span className="logo-title gradient-text">Vizzy Chat</span>
            <span className="brand-badge">
              <Sparkles size={10} /> Studio
            </span>
          </div>
          <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)', fontWeight: 500 }}>
            AI Visual & Prompt Creation Platform
          </div>
        </div>
      </div>

      <div className="header-actions">
        {/* DB Connection Status Badge */}
        <div 
          title={dbConnected ? "Database Active" : "Database Disconnected (Demo Mode)"}
          className="db-status-pill"
          style={dbConnected ? {} : { background: 'var(--bg-tertiary)', color: 'var(--text-muted)', borderColor: 'var(--border-color)' }}
        >
          <span className="db-dot" style={dbConnected ? {} : { background: 'var(--text-muted)', boxShadow: 'none' }} />
          <Database size={12} />
          <span>{dbConnected ? 'DB Online' : 'Local DB'}</span>
        </div>

        {/* User Mode Toggle */}
        <div className="mode-toggle">
          <button 
            className={`mode-btn ${userType === 'home' ? 'active' : ''}`}
            onClick={() => setUserType('home')}
          >
            <Home size={14} />
            <span>Home</span>
          </button>
          <button 
            className={`mode-btn ${userType === 'business' ? 'active' : ''}`}
            onClick={() => setUserType('business')}
          >
            <Briefcase size={14} />
            <span>Business</span>
          </button>
        </div>

        {/* Theme Toggle */}
        <button 
          className="icon-btn" 
          onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          title="Toggle Light/Dark Theme"
        >
          {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
        </button>

        {/* User Auth Section */}
        {user ? (
          <div className="user-badge">
            <div className="user-avatar">
              {user.username ? user.username[0].toUpperCase() : 'U'}
            </div>
            <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>{user.username}</span>
            <button 
              onClick={onLogout} 
              className="icon-btn" 
              style={{ width: '28px', height: '28px', border: 'none', background: 'transparent' }}
              title="Logout"
            >
              <LogOut size={14} />
            </button>
          </div>
        ) : (
          <button className="btn btn-primary" onClick={onOpenAuth}>
            <User size={16} />
            <span>Sign In</span>
          </button>
        )}
      </div>
    </header>
  );
}
