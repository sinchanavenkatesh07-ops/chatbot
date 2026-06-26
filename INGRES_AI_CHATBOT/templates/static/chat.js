const chatBox = document.getElementById("chat-box");
const historyList = document.getElementById("history-list");
const sendBtn = document.getElementById("send-btn");
const input = document.getElementById("user-input");

window.onload = function () {
  loadHistorySidebar();
};

function addMessage(text, sender) {
  const div = document.createElement("div");
  div.className = sender === "user" ? "user-msg msg" : "bot-msg msg";
  div.innerHTML = text.replace(/\n/g, "<br>");
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
}

async function sendMessage() {
  const message = input.value.trim();
  if (!message) return;

  addMessage(message, "user");
  input.value = "";

  const thinking = document.createElement("div");
  thinking.className = "bot-msg msg";
  thinking.textContent = "⌛ Thinking...";
  chatBox.appendChild(thinking);

  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message })
    });

    if (!response.ok) {
      thinking.remove();
      addMessage("❌ Server error: " + response.status, "bot");
      return;
    }

    const data = await response.json();
    thinking.remove();

    addMessage(data.reply, "bot");
    loadHistorySidebar();
    speakText(data.reply);

  } catch (err) {
    thinking.remove();
    addMessage("❌ Failed to connect to backend.", "bot");
    console.log(err);
  }
}

// Send button click
sendBtn.addEventListener("click", sendMessage);

// Enter key support
input.addEventListener("keypress", function (e) {
  if (e.key === "Enter") {
    sendMessage();
  }
});

// Sidebar history
async function loadHistorySidebar() {
  try {
    const res = await fetch("/chat_sessions");
    const sessions = await res.json();

    historyList.innerHTML = "";

    sessions.forEach(s => {
      const item = document.createElement("div");
      item.className = "history-item";
      item.innerHTML = `
        <div class="history-title">${s.title}</div>
        <div class="history-time">${s.timestamp}</div>
      `;
      item.onclick = () => loadSingleChat(s.id);
      historyList.appendChild(item);
    });

  } catch (err) {
    console.log("Sidebar error:", err);
  }
}

// Load one chat
async function loadSingleChat(chatId) {
  const res = await fetch(`/load_chat/${chatId}`);
  const chat = await res.json();

  chatBox.innerHTML = "";

  if (chat.message) {
    addMessage(chat.message, "user");
    addMessage(chat.reply, "bot");
  }
}

// Clear screen
function clearChatBox() {
  chatBox.innerHTML = "";
}

// Voice input
function startVoice() {
  if (!("webkitSpeechRecognition" in window)) {
    alert("Speech Recognition not supported!");
    return;
  }

  const recognition = new webkitSpeechRecognition();
  recognition.lang = "en-US";
  recognition.start();

  recognition.onresult = function (event) {
    const voiceText = event.results[0][0].transcript;
    input.value = voiceText;
    sendMessage();
  };
}

// Voice output
function speakText(text) {
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = "en-US";
  window.speechSynthesis.speak(speech);
}