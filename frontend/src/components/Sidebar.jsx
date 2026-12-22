import React, { useRef } from 'react';
import { 
  MessageSquare, Image as ImageIcon, Sparkles, Send, Upload, X, 
  Bot, Wand2, Eye, Paintbrush, Camera, Compass, Box, UserCheck 
} from 'lucide-react';

const STYLES = [
  { id: 'realistic', label: 'Realistic', icon: Camera },
  { id: 'artistic', label: 'Artistic', icon: Paintbrush },
  { id: 'cartoon', label: 'Cartoon', icon: Compass },
  { id: 'abstract', label: 'Abstract', icon: Box },
  { id: 'vintage', label: 'Vintage', icon: Eye },
  { id: 'portrait', label: 'Portrait', icon: UserCheck },
];

const HOME_EXAMPLES = [
  "Paint how my last year felt",
  "Renaissance-style futuristic artwork",
  "Dreamlike memory in sunset colors",
  "Vision board for personal goals"
];

const BUSINESS_EXAMPLES = [
  "Premium product presentation on marble",
  "Seasonal marketing campaign visual",
  "Minimalist Apple-style product render",
  "Consistent brand artwork concept"
];

export default function Sidebar({
  activeTab,
  setActiveTab,
  userType,
  selectedStyle,
  setSelectedStyle,
  prompt,
  setPrompt,
  transformPrompt,
  setTransformPrompt,
  selectedFile,
  setSelectedFile,
  previewUrl,
  setPreviewUrl,
  messages,
  llmMessage,
  setLlmMessage,
  onGenerateTextToImage,
  onGenerateImageToImage,
  onSendLlmChat,
  onEnhancePrompt,
  isEnhancing,
  isLoading
}) {
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
    }
  };

  const removeSelectedFile = () => {
    setSelectedFile(null);
    setPreviewUrl(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const examplePrompts = userType === 'home' ? HOME_EXAMPLES : BUSINESS_EXAMPLES;

  return (
    <aside className="sidebar">
      {/* Compact Studio Header & Navigation Tabs */}
      <div className="sidebar-header">
        <div className="studio-status-strip">
          <span style={{ display: 'flex', alignItems: 'center', gap: '5px', color: 'var(--text-primary)' }}>
            <Sparkles size={13} style={{ color: userType === 'home' ? 'var(--accent-purple)' : 'var(--accent-cyan)' }} />
            {userType === 'home' ? 'Personal Creative Studio' : 'Business Co-Pilot Mode'}
          </span>
          <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)', fontWeight: 600 }}>
            {STYLES.find((s) => s.id === selectedStyle)?.label} Style
          </span>
        </div>

        <div className="tab-nav">
          <button 
            className={`tab-item ${activeTab === 'text-to-image' ? 'active' : ''}`}
            onClick={() => setActiveTab('text-to-image')}
          >
            <MessageSquare size={13} />
            <span>Text to Image</span>
          </button>
          <button 
            className={`tab-item ${activeTab === 'image-to-image' ? 'active' : ''}`}
            onClick={() => setActiveTab('image-to-image')}
          >
            <ImageIcon size={13} />
            <span>Image Remix</span>
          </button>
          <button 
            className={`tab-item tab-llm ${activeTab === 'llm-chat' ? 'active' : ''}`}
            onClick={() => setActiveTab('llm-chat')}
          >
            <Bot size={13} />
            <span>AI Chat</span>
          </button>
        </div>
      </div>

      {/* Messages Scroll Area */}
      <div className="messages-container">
        {messages.length === 0 ? (
          <div className="welcome-card">
            <div className="welcome-orb">
              <Wand2 size={21} />
            </div>
            <h4 style={{ fontFamily: 'var(--font-display)', color: 'var(--text-primary)', marginBottom: '5px', fontSize: '1rem', fontWeight: 800 }}>
              Welcome to Vizzy Studio
            </h4>
            <p style={{ fontSize: '0.78rem', lineHeight: 1.45, color: 'var(--text-secondary)' }}>
              Pick a style below and describe anything — or click a starter idea:
            </p>
            <div className="welcome-chips">
              {examplePrompts.slice(0, 3).map((ex, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="welcome-chip"
                  onClick={() => {
                    setActiveTab('text-to-image');
                    setPrompt(ex);
                  }}
                >
                  "{ex}"
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, index) => (
            <div key={index} className={`message-bubble ${msg.message_type}`}>
              <div className={`bubble-avatar ${msg.message_type === 'user' ? 'user-av' : 'ai-av'}`}>
                {msg.message_type === 'user' ? 'U' : <Sparkles size={15} />}
              </div>
              <div className="bubble-content">
                <div>{msg.content}</div>
                {msg.image_url && (
                  <div style={{ marginTop: '7px', borderRadius: '10px', overflow: 'hidden', border: '1px solid var(--border-color)' }}>
                    <img 
                      src={msg.image_url} 
                      alt="Generated Visual" 
                      style={{ width: '100%', maxHeight: '125px', objectFit: 'cover', display: 'block' }} 
                    />
                  </div>
                )}
                <div style={{ fontSize: '0.68rem', color: msg.message_type === 'user' ? 'rgba(255,255,255,0.85)' : 'var(--text-muted)', marginTop: '4px', textAlign: 'right' }}>
                  {msg.style && <span style={{ textTransform: 'capitalize', marginRight: '6px' }}>• {msg.style}</span>}
                </div>
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Studio Container */}
      <div className="input-studio">
        {/* Single-Row Style Selection Pill Strip */}
        <div style={{ marginBottom: '8px' }}>
          <div className="styles-strip">
            {STYLES.map((st) => {
              const StyleIcon = st.icon;
              return (
                <button
                  key={st.id}
                  type="button"
                  className={`style-card ${selectedStyle === st.id ? 'selected' : ''}`}
                  onClick={() => setSelectedStyle(st.id)}
                >
                  <StyleIcon size={12} />
                  <span>{st.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Text to Image Form */}
        {activeTab === 'text-to-image' && (
          <form onSubmit={onGenerateTextToImage} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {/* Prompt Textarea */}
            <textarea
              className="prompt-textarea"
              rows="2"
              placeholder="Describe what you want to create..."
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
            />

            {/* Clean Actions Toolbar */}
            <div className="controls-bar">
              <button
                type="button"
                className="btn btn-magic"
                onClick={onEnhancePrompt}
                disabled={isEnhancing || !prompt.trim()}
                title="Use LLM to automatically enhance and expand prompt detail"
                style={{ padding: '8px 13px', fontSize: '0.78rem' }}
              >
                <Wand2 size={14} />
                <span>{isEnhancing ? 'Enhancing...' : '✨ Magic Enhance'}</span>
              </button>

              <button 
                type="submit" 
                className="btn btn-primary" 
                disabled={isLoading || !prompt.trim()}
                style={{ padding: '8px 18px', fontSize: '0.82rem' }}
              >
                <Send size={14} />
                <span>Generate</span>
              </button>
            </div>
          </form>
        )}

        {/* Image to Image Form */}
        {activeTab === 'image-to-image' && (
          <form onSubmit={onGenerateImageToImage} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {previewUrl ? (
              <div className="preview-thumb-strip">
                <img src={previewUrl} alt="Upload preview" />
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-primary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {selectedFile?.name || 'Image ready'}
                  </div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                    Ready to remix
                  </div>
                </div>
                <button type="button" className="remove-thumb" onClick={removeSelectedFile} title="Remove image">
                  <X size={14} />
                </button>
              </div>
            ) : (
              <div 
                className="dropzone"
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={handleDrop}
              >
                <Upload size={18} style={{ color: 'var(--accent-purple)', flexShrink: 0 }} />
                <div style={{ textAlign: 'left' }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                    Upload or drop a photo
                  </div>
                  <div style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>
                    PNG, JPG, WEBP
                  </div>
                </div>
                <input 
                  type="file" 
                  ref={fileInputRef} 
                  onChange={handleFileChange} 
                  accept="image/*" 
                  hidden 
                />
              </div>
            )}

            <textarea
              className="prompt-textarea"
              rows="2"
              placeholder="How should we transform this image? (e.g. cartoon, cyberpunk neon)"
              value={transformPrompt}
              onChange={(e) => setTransformPrompt(e.target.value)}
            />

            <div className="controls-bar">
              <button
                type="button"
                className="btn btn-magic"
                onClick={onEnhancePrompt}
                disabled={isEnhancing || !transformPrompt.trim()}
                title="Use LLM to enhance transformation prompt"
                style={{ padding: '8px 13px', fontSize: '0.78rem' }}
              >
                <Wand2 size={14} />
                <span>{isEnhancing ? 'Enhancing...' : '✨ Magic AI'}</span>
              </button>

              <button 
                type="submit" 
                className="btn btn-primary" 
                disabled={isLoading || !selectedFile || !transformPrompt.trim()}
                style={{ padding: '8px 18px', fontSize: '0.82rem' }}
              >
                <Wand2 size={14} />
                <span>Transform</span>
              </button>
            </div>
          </form>
        )}

        {/* LLM Assistant Chat Form */}
        {activeTab === 'llm-chat' && (
          <form onSubmit={onSendLlmChat} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <textarea
              className="prompt-textarea"
              rows="3"
              placeholder="Ask Vizzy AI for prompt ideas, visual concept guidance, or art advice..."
              value={llmMessage}
              onChange={(e) => setLlmMessage(e.target.value)}
            />

            <div className="controls-bar">
              <span style={{ fontSize: '0.75rem', color: 'var(--accent-cyan)', display: 'flex', alignItems: 'center', gap: '4px', fontWeight: 600 }}>
                <Bot size={14} /> Vizzy AI Assistant
              </span>
              <button 
                type="submit" 
                className="btn btn-primary" 
                style={{ background: 'var(--gradient-primary)', padding: '8px 18px', fontSize: '0.82rem' }}
                disabled={isLoading || !llmMessage.trim()}
              >
                <Send size={14} />
                <span>Ask AI</span>
              </button>
            </div>
          </form>
        )}
      </div>
    </aside>
  );
}
