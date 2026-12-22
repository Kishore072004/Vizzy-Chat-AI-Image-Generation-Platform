import React from 'react';
import { X, Download, Copy, RefreshCw, Calendar, Tag, Layers } from 'lucide-react';

export default function LightboxModal({ image, onClose, onReusePrompt }) {
  if (!image) return null;

  const handleDownload = () => {
    const a = document.createElement('a');
    a.href = image.image_url;
    a.download = `vizzy-creation-${Date.now()}.png`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const handleCopyPrompt = () => {
    if (image.prompt) {
      navigator.clipboard.writeText(image.prompt);
      alert('Prompt copied to clipboard!');
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="lightbox-content" onClick={(e) => e.stopPropagation()}>
        {/* Image Preview */}
        <div className="lightbox-image-wrap">
          <img src={image.image_url} alt={image.prompt || 'Artwork'} />
        </div>

        {/* Info & Actions Sidebar */}
        <div className="lightbox-details">
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                Artwork Details
              </h3>
              <button className="icon-btn" onClick={onClose}>
                <X size={18} />
              </button>
            </div>

            {/* Badges */}
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '16px' }}>
              {image.style && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '5px', fontSize: '0.78rem', fontWeight: 600, background: 'var(--bg-tertiary)', padding: '5px 11px', borderRadius: 'var(--radius-full)', border: '1px solid var(--border-color)', color: 'var(--text-primary)' }}>
                  <Tag size={12} style={{ color: 'var(--accent-purple)' }} />
                  <span style={{ textTransform: 'capitalize' }}>{image.style}</span>
                </div>
              )}
              {image.generation_type && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '5px', fontSize: '0.78rem', fontWeight: 600, background: 'var(--bg-tertiary)', padding: '5px 11px', borderRadius: 'var(--radius-full)', border: '1px solid var(--border-color)', color: 'var(--text-primary)' }}>
                  <Layers size={12} style={{ color: 'var(--accent-cyan)' }} />
                  <span>{image.generation_type}</span>
                </div>
              )}
            </div>

            {/* Prompt Text */}
            <div style={{ marginBottom: '20px' }}>
              <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', display: 'block', marginBottom: '6px' }}>
                GENERATION PROMPT
              </label>
              <div style={{ background: 'var(--bg-tertiary)', padding: '12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '0.88rem', color: 'var(--text-primary)', lineHeight: 1.5 }}>
                {image.prompt || 'No prompt specified'}
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <button className="btn btn-primary" onClick={handleDownload} style={{ width: '100%' }}>
              <Download size={16} />
              <span>Download Image</span>
            </button>

            <button 
              className="btn btn-secondary" 
              onClick={() => {
                onReusePrompt(image.prompt, image.style);
                onClose();
              }}
              style={{ width: '100%' }}
            >
              <RefreshCw size={16} />
              <span>Use Prompt in Studio</span>
            </button>

            <button className="btn btn-secondary" onClick={handleCopyPrompt} style={{ width: '100%' }}>
              <Copy size={16} />
              <span>Copy Prompt Text</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
