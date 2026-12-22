import React, { useState } from 'react';
import { Sparkles, Download, Maximize2, Copy, RefreshCw, Wand2 } from 'lucide-react';

export default function Gallery({ 
  gallery, 
  onSelectImage, 
  onReusePrompt 
}) {
  const [filter, setFilter] = useState('all');

  const filteredGallery = gallery.filter((item) => {
    if (filter === 'text-to-image') return item.generation_type === 'text-to-image';
    if (filter === 'image-to-image') return item.generation_type === 'image-to-image';
    return true;
  });

  const handleDownload = (e, imageUrl, filename) => {
    e.stopPropagation();
    const a = document.createElement('a');
    a.href = imageUrl;
    a.download = filename || 'vizzy-chat-art.png';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const handleCopyUrl = (e, url) => {
    e.stopPropagation();
    navigator.clipboard.writeText(url);
    alert('Image link copied to clipboard!');
  };

  return (
    <main className="gallery-container">
      {/* Gallery Header */}
      <div className="gallery-header">
        <div className="gallery-title">
          <Sparkles style={{ color: 'var(--accent-purple)' }} size={21} />
          <span>Generated Artwork Studio</span>
          <span className="gallery-count-badge">
            {gallery.length} {gallery.length === 1 ? 'creation' : 'creations'}
          </span>
        </div>

        {/* Filter Pills */}
        <div style={{ display: 'flex', gap: '8px' }}>
          <button 
            className={`pill ${filter === 'all' ? 'active' : ''}`}
            onClick={() => setFilter('all')}
            style={filter === 'all' ? { background: 'var(--gradient-primary)', color: 'white', borderColor: 'transparent', boxShadow: '0 4px 12px rgba(139, 92, 246, 0.28)' } : {}}
          >
            All
          </button>
          <button 
            className={`pill ${filter === 'text-to-image' ? 'active' : ''}`}
            onClick={() => setFilter('text-to-image')}
            style={filter === 'text-to-image' ? { background: 'var(--gradient-primary)', color: 'white', borderColor: 'transparent', boxShadow: '0 4px 12px rgba(139, 92, 246, 0.28)' } : {}}
          >
            Text to Image
          </button>
          <button 
            className={`pill ${filter === 'image-to-image' ? 'active' : ''}`}
            onClick={() => setFilter('image-to-image')}
            style={filter === 'image-to-image' ? { background: 'var(--gradient-primary)', color: 'white', borderColor: 'transparent', boxShadow: '0 4px 12px rgba(139, 92, 246, 0.28)' } : {}}
          >
            Image to Image
          </button>
        </div>
      </div>

      {/* Gallery Grid */}
      <div className="gallery-grid">
        {filteredGallery.length === 0 ? (
          <div className="gallery-empty">
            <div className="empty-orb">
              <Wand2 size={34} />
            </div>
            <h3 style={{ fontFamily: 'var(--font-display)', fontSize: '1.45rem', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '8px', letterSpacing: '-0.02em' }}>
              Your Pastel Canvas Awaits
            </h3>
            <p style={{ maxWidth: '430px', fontSize: '0.9rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              Describe a scene on the left or upload any photo to transform its style. Every creation renders in crisp high resolution.
            </p>
            <div className="empty-feature-grid">
              <div className="empty-feature-pill">
                ✨ Text to Image
                <span>Photorealistic &amp; 3D AI art</span>
              </div>
              <div className="empty-feature-pill">
                🎨 Image Remix
                <span>Cartoon, Oil, Vintage &amp; Neon</span>
              </div>
              <div className="empty-feature-pill">
                🪄 Magic AI Prompt
                <span>Instant Gemini enhancement</span>
              </div>
            </div>
          </div>
        ) : (
          filteredGallery.map((item, idx) => (
            <div 
              key={item.id || idx} 
              className="art-card"
              onClick={() => onSelectImage(item)}
            >
              <img 
                src={item.image_url} 
                alt={item.prompt || 'Generated art'} 
                className="art-card-img" 
                loading="lazy"
              />

              {/* Hover Overlay */}
              <div className="art-card-overlay">
                <div style={{ display: 'flex', gap: '6px', marginBottom: '6px' }}>
                  {item.style && (
                    <span 
                      style={{ 
                        fontSize: '0.7rem', 
                        padding: '2px 8px', 
                        borderRadius: 'var(--radius-full)', 
                        background: 'rgba(139, 92, 246, 0.6)', 
                        color: 'white',
                        textTransform: 'capitalize'
                      }}
                    >
                      {item.style}
                    </span>
                  )}
                  {item.generation_type && (
                    <span 
                      style={{ 
                        fontSize: '0.7rem', 
                        padding: '2px 8px', 
                        borderRadius: 'var(--radius-full)', 
                        background: 'rgba(6, 182, 212, 0.6)', 
                        color: 'white'
                      }}
                    >
                      {item.generation_type}
                    </span>
                  )}
                </div>

                <p className="art-card-prompt">{item.prompt}</p>

                <div className="art-card-actions">
                  <button 
                    className="card-action-btn"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelectImage(item);
                    }}
                    title="View Fullscreen"
                  >
                    <Maximize2 size={12} />
                    <span>View</span>
                  </button>

                  <button 
                    className="card-action-btn"
                    onClick={(e) => handleDownload(e, item.image_url, `vizzy-${idx}.png`)}
                    title="Download Image"
                  >
                    <Download size={12} />
                    <span>Download</span>
                  </button>

                  {item.prompt && (
                    <button 
                      className="card-action-btn"
                      onClick={(e) => {
                        e.stopPropagation();
                        onReusePrompt(item.prompt, item.style);
                      }}
                      title="Reuse Prompt in Input Studio"
                    >
                      <RefreshCw size={12} />
                      <span>Reuse</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </main>
  );
}
