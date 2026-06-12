/**
 * SmartVoice AI - Main Application Logic
 * Handles UI interactions, dark mode, chat interface, and speech recognition.
 */
document.addEventListener('DOMContentLoaded', () => {
    // --- DOM Elements ---
    const htmlEl = document.documentElement;
    const themeToggleBtn = document.getElementById('themeToggleBtn');
    const themeIcon = document.getElementById('themeIcon');
    const themeText = document.getElementById('themeText');
    
    const sidebar = document.getElementById('sidebar');
    const openSidebarBtn = document.getElementById('openSidebar');
    const closeSidebarBtn = document.getElementById('closeSidebar');
    
    const userInput = document.getElementById('userInput');
    const sendBtn = document.getElementById('sendBtn');
    const voiceBtn = document.getElementById('voiceBtn');
    const charCount = document.getElementById('charCount');
    const inputContainer = document.querySelector('.input-container');
    
    const chatArea = document.getElementById('chatArea');
    const messagesContainer = document.getElementById('messagesContainer');
    const welcomeScreen = document.getElementById('welcomeScreen');
    const typingIndicator = document.getElementById('typingIndicator');
    
    const newChatBtn = document.getElementById('newChatBtn');
    const clearChatBtn = document.getElementById('clearChatBtn');
    const chatHistoryList = document.getElementById('chatHistoryList');
    const suggestionChips = document.querySelectorAll('.chip');
    // --- State ---
    let chatHistory = JSON.parse(localStorage.getItem('smartvoice_history')) || [];
    let isRecording = false;
    let recognition = null;
    const MAX_CHARS = 2000;
    // Configure marked.js for markdown parsing
    marked.setOptions({
        highlight: function(code, lang) {
            const language = hljs.getLanguage(lang) ? lang : 'plaintext';
            return hljs.highlight(code, { language }).value;
        },
        langPrefix: 'hljs language-'
    });
    // --- Initialization ---
    function init() {
        // Theme init
        const savedTheme = localStorage.getItem('theme') || 'dark';
        setTheme(savedTheme);
        // Load History
        renderChatHistoryList();
        // Check Speech API support
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            recognition = new SpeechRecognition();
            recognition.continuous = false;
            recognition.interimResults = true;
            
            recognition.onstart = () => {
                isRecording = true;
                voiceBtn.classList.add('active');
                inputContainer.classList.add('recording');
                userInput.placeholder = "Listening...";
            };
            
            recognition.onresult = (event) => {
                let interimTranscript = '';
                let finalTranscript = '';
                
                for (let i = event.resultIndex; i < event.results.length; ++i) {
                    if (event.results[i].isFinal) {
                        finalTranscript += event.results[i][0].transcript;
                    } else {
                        interimTranscript += event.results[i][0].transcript;
                    }
                }
                
                if (finalTranscript) {
                    const currentVal = userInput.value;
                    userInput.value = currentVal + (currentVal ? ' ' : '') + finalTranscript;
                    handleInputResize();
                    updateCharCount();
                    checkInputState();
                }
            };
            
            recognition.onerror = (event) => {
                console.error('Speech recognition error', event.error);
                stopRecording();
            };
            
            recognition.onend = () => {
                stopRecording();
            };
        } else {
            voiceBtn.style.display = 'none'; // Hide if not supported
            console.warn('Speech Recognition API not supported in this browser.');
        }
    }
    // --- Event Listeners ---
    
    // Theme Toggle
    themeToggleBtn.addEventListener('click', () => {
        const currentTheme = htmlEl.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        setTheme(newTheme);
    });
    // Sidebar Toggle (Mobile)
    openSidebarBtn.addEventListener('click', () => {
        sidebar.classList.add('active');
    });
    closeSidebarBtn.addEventListener('click', () => {
        sidebar.classList.remove('active');
    });
    // Input Handling
    userInput.addEventListener('input', () => {
        handleInputResize();
        updateCharCount();
        checkInputState();
    });
    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (userInput.value.trim().length > 0) {
                sendMessage();
            }
        }
    });
    sendBtn.addEventListener('click', sendMessage);
    // Voice Input
    voiceBtn.addEventListener('click', () => {
        if (!recognition) return;
        
        if (isRecording) {
            stopRecording();
        } else {
            try {
                recognition.start();
            } catch (err) {
                console.error("Audio capture error:", err);
            }
        }
    });
    // Suggestion Chips
    suggestionChips.forEach(chip => {
        chip.addEventListener('click', () => {
            userInput.value = chip.textContent;
            handleInputResize();
            updateCharCount();
            checkInputState();
            userInput.focus();
        });
    });
    // Chat Management Actions
    newChatBtn.addEventListener('click', () => {
        messagesContainer.innerHTML = '';
        welcomeScreen.style.display = 'flex';
        // In a real app, you'd reset conversation ID here
    });
    clearChatBtn.addEventListener('click', () => {
        if(confirm('Are you sure you want to clear all history?')) {
            chatHistory = [];
            saveHistory();
            renderChatHistoryList();
            messagesContainer.innerHTML = '';
            welcomeScreen.style.display = 'flex';
        }
    });
    // --- Functions ---
    function setTheme(theme) {
        htmlEl.setAttribute('data-theme', theme);
        localStorage.setItem('theme', theme);
        if (theme === 'dark') {
            themeIcon.className = 'bx bx-sun';
            themeText.textContent = 'Light Mode';
        } else {
            themeIcon.className = 'bx bx-moon';
            themeText.textContent = 'Dark Mode';
        }
    }
    function handleInputResize() {
        userInput.style.height = 'auto';
        userInput.style.height = (userInput.scrollHeight) + 'px';
        if(userInput.value === '') {
            userInput.style.height = 'auto';
        }
    }
    function updateCharCount() {
        const len = userInput.value.length;
        charCount.textContent = `${len} / ${MAX_CHARS}`;
        if (len >= MAX_CHARS) {
            charCount.style.color = 'var(--danger)';
        } else {
            charCount.style.color = 'var(--text-secondary)';
        }
    }
    function checkInputState() {
        if (userInput.value.trim().length > 0) {
            sendBtn.disabled = false;
        } else {
            sendBtn.disabled = true;
        }
    }
    function stopRecording() {
        if (recognition) {
            recognition.stop();
        }
        isRecording = false;
        voiceBtn.classList.remove('active');
        inputContainer.classList.remove('recording');
        userInput.placeholder = "Message SmartVoice AI...";
    }
    async function sendMessage() {
        const message = userInput.value.trim();
        if (!message) return;
        // Hide welcome screen
        welcomeScreen.style.display = 'none';
        // Add user message
        addMessageToUI('user', message);
        
        // Reset input
        userInput.value = '';
        handleInputResize();
        updateCharCount();
        checkInputState();
        // Show typing indicator
        showTypingIndicator();
        scrollToBottom();
        // Fetch AI response from backend
        try {
            const response = await fetchAIResponse(message);
            hideTypingIndicator();
            addMessageToUI('bot', response, true);
            
            // Save to history if it's the first message of a theoretical session
            if (chatHistory.length === 0 || !chatHistory.find(h => h.title === message.substring(0, 30))) {
                addToHistory(message);
            }
        } catch (error) {
            hideTypingIndicator();
            addMessageToUI('bot', '**Error:** Failed to connect to the AI service. Please try again.');
        }
    }
    function addMessageToUI(role, content, animateTyping = false) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role}`;
        
        const avatar = document.createElement('div');
        avatar.className = 'avatar';
        avatar.innerHTML = role === 'bot' ? "<i class='bx bx-bot'></i>" : "<i class='bx bx-user'></i>";
        
        const contentWrapper = document.createElement('div');
        contentWrapper.style.display = 'flex';
        contentWrapper.style.flexDirection = 'column';
        contentWrapper.style.maxWidth = '100%';
        contentWrapper.style.flex = '1';
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        if (role === 'bot') {
            // Parse Markdown
            contentDiv.innerHTML = marked.parse(content);
            
            // Add copy button for bot messages
            const actionsDiv = document.createElement('div');
            actionsDiv.className = 'message-actions';
            const copyBtn = document.createElement('button');
            copyBtn.className = 'action-btn';
            copyBtn.innerHTML = "<i class='bx bx-copy'></i>";
            copyBtn.title = "Copy response";
            copyBtn.onclick = () => {
                navigator.clipboard.writeText(content).then(() => {
                    copyBtn.innerHTML = "<i class='bx bx-check'></i>";
                    setTimeout(() => copyBtn.innerHTML = "<i class='bx bx-copy'></i>", 2000);
                });
            };
            actionsDiv.appendChild(copyBtn);
            
            contentWrapper.appendChild(contentDiv);
            contentWrapper.appendChild(actionsDiv);
            
            // Apply syntax highlighting
            contentWrapper.querySelectorAll('pre code').forEach((block) => {
                hljs.highlightElement(block);
            });
        } else {
            contentDiv.textContent = content; // User text is plain
            contentWrapper.appendChild(contentDiv);
        }
        msgDiv.appendChild(avatar);
        msgDiv.appendChild(contentWrapper);
        
        messagesContainer.appendChild(msgDiv);
        scrollToBottom();
    }
    function showTypingIndicator() {
        typingIndicator.style.display = 'flex';
        chatArea.appendChild(typingIndicator); // Move to bottom
        scrollToBottom();
    }
    function hideTypingIndicator() {
        typingIndicator.style.display = 'none';
    }
    function scrollToBottom() {
        chatArea.scrollTop = chatArea.scrollHeight;
    }
    function addToHistory(title) {
        const shortTitle = title.length > 30 ? title.substring(0, 30) + '...' : title;
        chatHistory.unshift({
            id: Date.now().toString(),
            title: shortTitle
        });
        // Keep only last 20
        if (chatHistory.length > 20) chatHistory.pop();
        
        saveHistory();
        renderChatHistoryList();
    }
    function saveHistory() {
        localStorage.setItem('smartvoice_history', JSON.stringify(chatHistory));
    }
    function renderChatHistoryList() {
        chatHistoryList.innerHTML = '';
        if (chatHistory.length === 0) {
            chatHistoryList.innerHTML = '<li class="history-item" style="color: var(--text-secondary); cursor: default;">No recent chats</li>';
            return;
        }
        chatHistory.forEach(item => {
            const li = document.createElement('li');
            li.className = 'history-item';
            li.innerHTML = `
                <i class='bx bx-message-rounded-dots'></i>
                <span class="history-title">${item.title}</span>
            `;
            li.addEventListener('click', () => {
                // Simulate loading past chat
                messagesContainer.innerHTML = '';
                welcomeScreen.style.display = 'none';
                addMessageToUI('user', item.title);
                addMessageToUI('bot', "This is a loaded historical conversation. \n\n*Note: Simulated feature.*");
                if(window.innerWidth <= 768) {
                    sidebar.classList.remove('active');
                }
            });
            chatHistoryList.appendChild(li);
        });
    }
    // --- API Integration ---
    async function fetchAIResponse(userMessage) {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message: userMessage })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        if (data.response && data.response.startsWith("Error:")) {
            throw new Error(data.response);
        }
        
        return data.response;
    }
    // Run
    init();
});
