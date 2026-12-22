import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import Gallery from './components/Gallery';
import LightboxModal from './components/LightboxModal';
import AuthModal from './components/AuthModal';
import LoadingOverlay from './components/LoadingOverlay';

const API_BASE = window.location.origin.includes('5173') 
  ? 'http://127.0.0.1:8000' 
  : '';

export const formatImageUrl = (url) => {
  if (!url) return '';
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:')) return url;
  return `${API_BASE}${url.startsWith('/') ? '' : '/'}${url}`;
};

export default function App() {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('vizzy_token') || '');
  const [userType, setUserType] = useState('home');
  const [activeTab, setActiveTab] = useState('text-to-image');
  const [selectedStyle, setSelectedStyle] = useState('realistic');
  const [theme, setTheme] = useState('light');
  const [dbConnected, setDbConnected] = useState(true);

  // Form states
  const [prompt, setPrompt] = useState('');
  const [transformPrompt, setTransformPrompt] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [llmMessage, setLlmMessage] = useState('');

  // UI & Data states
  const [messages, setMessages] = useState([]);
  const [gallery, setGallery] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [loadingText, setLoadingText] = useState('Envisioning visual content...');
  const [isEnhancing, setIsEnhancing] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [selectedLightboxImage, setSelectedLightboxImage] = useState(null);

  // Apply theme to body
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  // Check health and authenticate user on mount
  useEffect(() => {
    checkHealth();
    if (token) {
      fetchCurrentUser(token);
    }
  }, [token]);

  const checkHealth = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/health`);
      if (res.ok) {
        const data = await res.json();
        setDbConnected(data.database_connected !== false);
      }
    } catch (e) {
      console.warn("Backend health check warning:", e);
    }
  };

  const loadUserSessions = async (authToken) => {
    try {
      const res = await fetch(`${API_BASE}/api/chat/sessions`, {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });
      if (res.ok) {
        const sessions = await res.json();
        if (sessions && sessions.length > 0) {
          const latest = sessions[0];
          const sessionRes = await fetch(`${API_BASE}/api/chat/sessions/${latest.id}`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
          });
          if (sessionRes.ok) {
            const sessionData = await sessionRes.json();
            if (sessionData.messages && sessionData.messages.length > 0) {
              setMessages(sessionData.messages.map(m => ({
                ...m,
                image_url: m.image_url ? formatImageUrl(m.image_url) : null
              })));

              const arts = sessionData.messages
                .filter(m => m.image_url)
                .map(m => ({
                  id: m.id,
                  prompt: m.prompt || m.content,
                  style: m.style || 'realistic',
                  image_url: formatImageUrl(m.image_url),
                  generation_type: m.generation_type || 'text-to-image',
                  created_at: m.created_at
                }));
              setGallery(arts.reverse());
            }
          }
        }
      }
    } catch (e) {
      console.warn("Failed to load user session history:", e);
    }
  };

  const fetchCurrentUser = async (authToken) => {
    try {
      const res = await fetch(`${API_BASE}/api/me`, {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });
      if (res.ok) {
        const userData = await res.json();
        setUser(userData);
        if (userData.user_type) setUserType(userData.user_type);
        loadUserSessions(authToken);
      } else {
        localStorage.removeItem('vizzy_token');
        setToken('');
      }
    } catch (e) {
      console.error("Failed to fetch user:", e);
    }
  };

  const handleLogin = async ({ username, password }) => {
    const res = await fetch(`${API_BASE}/api/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Login failed');
    }
    localStorage.setItem('vizzy_token', data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    if (data.user?.user_type) setUserType(data.user.user_type);
    loadUserSessions(data.access_token);
  };

  const handleRegister = async ({ username, email, full_name, password, user_type }) => {
    const res = await fetch(`${API_BASE}/api/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, email, full_name, password, user_type })
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Registration failed');
    }
    localStorage.setItem('vizzy_token', data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    if (data.user?.user_type) setUserType(data.user.user_type);
    loadUserSessions(data.access_token);
  };

  const handleLogout = () => {
    localStorage.removeItem('vizzy_token');
    setToken('');
    setUser(null);
    setMessages([]);
    setGallery([]);
  };

  // Enhance prompt with LLM
  const handleEnhancePrompt = async () => {
    const targetPrompt = activeTab === 'image-to-image' ? transformPrompt : prompt;
    if (!targetPrompt.trim()) return;

    setIsEnhancing(true);
    try {
      const res = await fetch(`${API_BASE}/api/llm/enhance-prompt`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: targetPrompt,
          style: selectedStyle,
          user_type: userType
        })
      });
      const data = await res.json();
      if (data.success && data.enhanced_prompt) {
        if (activeTab === 'image-to-image') {
          setTransformPrompt(data.enhanced_prompt);
        } else {
          setPrompt(data.enhanced_prompt);
        }
      }
    } catch (e) {
      console.error("Failed to enhance prompt:", e);
    } finally {
      setIsEnhancing(false);
    }
  };

  // Send LLM Chat
  const handleSendLlmChat = async (e) => {
    if (e) e.preventDefault();
    if (!llmMessage.trim()) return;

    const userText = llmMessage;
    setLlmMessage('');
    setMessages(prev => [...prev, { message_type: 'user', content: userText }]);

    setIsLoading(true);
    setLoadingText('Consulting LLM AI Visual Assistant...');

    try {
      const res = await fetch(`${API_BASE}/api/llm/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: userText,
          style: selectedStyle,
          user_type: userType
        })
      });
      const data = await res.json();
      if (data.success) {
        setMessages(prev => [...prev, {
          message_type: 'assistant',
          content: data.message,
          style: selectedStyle
        }]);
      }
    } catch (e) {
      setMessages(prev => [...prev, {
        message_type: 'assistant',
        content: `Error connecting to AI Assistant: ${e.message}`
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  // Generate Text-to-Image
  const handleGenerateTextToImage = async (e) => {
    if (e) e.preventDefault();
    if (!prompt.trim()) return;

    const currentPrompt = prompt;
    setMessages(prev => [...prev, {
      message_type: 'user',
      content: currentPrompt,
      style: selectedStyle,
      generation_type: 'text-to-image'
    }]);

    setIsLoading(true);
    setLoadingText('Creating your visual artwork with Freepik Mystic AI...');

    const formData = new FormData();
    formData.append('prompt', currentPrompt);
    formData.append('style', selectedStyle);
    formData.append('user_type', userType);

    const headers = {};
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
      const res = await fetch(`${API_BASE}/api/generate/text-to-image`, {
        method: 'POST',
        headers,
        body: formData
      });
      const data = await res.json();

      if (res.ok && data.success) {
        let imageUrl = null;
        if (data.data?.data?.generated && data.data.data.generated.length > 0) {
          imageUrl = formatImageUrl(data.data.data.generated[0]);
        } else if (data.data?.data?.images && data.data.data.images.length > 0) {
          imageUrl = formatImageUrl(data.data.data.images[0]);
        } else if (data.data?.data?.image_url) {
          imageUrl = formatImageUrl(data.data.data.image_url);
        }

        const newArt = {
          id: Date.now(),
          prompt: currentPrompt,
          style: selectedStyle,
          image_url: imageUrl,
          generation_type: 'text-to-image',
          created_at: new Date().toISOString()
        };

        if (imageUrl) {
          setGallery(prev => [newArt, ...prev]);
        }

        setMessages(prev => [...prev, {
          message_type: 'assistant',
          content: "I've created your visual artwork!",
          image_url: imageUrl,
          style: selectedStyle,
          prompt: currentPrompt
        }]);

        setPrompt('');
      } else {
        const errorMsg = data.error || data.detail || 'Image generation failed';
        setMessages(prev => [...prev, {
          message_type: 'assistant',
          content: `⚠️ Generation Error: ${errorMsg}`
        }]);
      }
    } catch (e) {
      setMessages(prev => [...prev, {
        message_type: 'assistant',
        content: `⚠️ Network Exception: ${e.message}`
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  // Generate Image-to-Image
  const handleGenerateImageToImage = async (e) => {
    if (e) e.preventDefault();
    if (!selectedFile || !transformPrompt.trim()) return;

    const currentPrompt = transformPrompt;
    setMessages(prev => [...prev, {
      message_type: 'user',
      content: `Transform image: ${currentPrompt}`,
      style: selectedStyle,
      generation_type: 'image-to-image'
    }]);

    setIsLoading(true);
    setLoadingText('Transforming image with Stability AI / Freepik Mystic...');

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('prompt', currentPrompt);
    formData.append('style', selectedStyle);
    formData.append('user_type', userType);

    const headers = {};
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
      const res = await fetch(`${API_BASE}/api/generate/image-to-image`, {
        method: 'POST',
        headers,
        body: formData
      });
      const data = await res.json();

      if (res.ok && data.success) {
        let imageUrl = null;
        if (data.data?.data?.generated && data.data.data.generated.length > 0) {
          imageUrl = formatImageUrl(data.data.data.generated[0]);
        } else if (data.data?.data?.images && data.data.data.images.length > 0) {
          imageUrl = formatImageUrl(data.data.data.images[0]);
        } else if (data.data?.data?.image_url) {
          imageUrl = formatImageUrl(data.data.data.image_url);
        }

        const newArt = {
          id: Date.now(),
          prompt: currentPrompt,
          style: selectedStyle,
          image_url: imageUrl,
          generation_type: 'image-to-image',
          created_at: new Date().toISOString()
        };

        if (imageUrl) {
          setGallery(prev => [newArt, ...prev]);
        }

        setMessages(prev => [...prev, {
          message_type: 'assistant',
          content: "I've transformed your image!",
          image_url: imageUrl,
          style: selectedStyle,
          prompt: currentPrompt
        }]);

        setTransformPrompt('');
        setSelectedFile(null);
        setPreviewUrl(null);
      } else {
        const errorMsg = data.error || data.detail || 'Image transformation failed';
        setMessages(prev => [...prev, {
          message_type: 'assistant',
          content: `⚠️ Transformation Error: ${errorMsg}`
        }]);
      }
    } catch (e) {
      setMessages(prev => [...prev, {
        message_type: 'assistant',
        content: `⚠️ Network Exception: ${e.message}`
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleReusePrompt = (reusedPrompt, style) => {
    setActiveTab('text-to-image');
    setPrompt(reusedPrompt);
    if (style) setSelectedStyle(style);
  };

  return (
    <div className="app-container">
      {/* Top Navigation */}
      <Header
        user={user}
        userType={userType}
        setUserType={setUserType}
        theme={theme}
        setTheme={setTheme}
        onOpenAuth={() => setAuthModalOpen(true)}
        onLogout={handleLogout}
        dbConnected={dbConnected}
      />

      {/* Main Split Layout */}
      <div className="main-layout">
        <Sidebar
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          userType={userType}
          selectedStyle={selectedStyle}
          setSelectedStyle={setSelectedStyle}
          prompt={prompt}
          setPrompt={setPrompt}
          transformPrompt={transformPrompt}
          setTransformPrompt={setTransformPrompt}
          selectedFile={selectedFile}
          setSelectedFile={setSelectedFile}
          previewUrl={previewUrl}
          setPreviewUrl={setPreviewUrl}
          messages={messages}
          llmMessage={llmMessage}
          setLlmMessage={setLlmMessage}
          onGenerateTextToImage={handleGenerateTextToImage}
          onGenerateImageToImage={handleGenerateImageToImage}
          onSendLlmChat={handleSendLlmChat}
          onEnhancePrompt={handleEnhancePrompt}
          isEnhancing={isEnhancing}
          isLoading={isLoading}
        />

        <Gallery
          gallery={gallery}
          onSelectImage={(img) => setSelectedLightboxImage(img)}
          onReusePrompt={handleReusePrompt}
        />
      </div>

      {/* Modals & Overlays */}
      <LightboxModal
        image={selectedLightboxImage}
        onClose={() => setSelectedLightboxImage(null)}
        onReusePrompt={handleReusePrompt}
      />

      <AuthModal
        isOpen={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onLogin={handleLogin}
        onRegister={handleRegister}
      />

      <LoadingOverlay
        isVisible={isLoading}
        message={loadingText}
      />
    </div>
  );
}
