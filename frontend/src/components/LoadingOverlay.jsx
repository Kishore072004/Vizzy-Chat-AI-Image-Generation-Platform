import React from 'react';
import { Sparkles } from 'lucide-react';

export default function LoadingOverlay({ isVisible, message }) {
  if (!isVisible) return null;

  return (
    <div className="loading-overlay">
      <div className="loading-card">
        <div className="spinner-ring" />
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '1.05rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          <Sparkles size={18} style={{ color: 'var(--accent-purple)' }} />
          <span>{message || 'Envisioning visual content...'}</span>
        </div>
        <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: '6px' }}>
          Synthesizing high-resolution art using AI models
        </div>
      </div>
    </div>
  );
}
