

// ==================== SWARM REBUILD (MULTIPLAYER CURSORS) ====================
function toggleSwarmRebuild() {
  if (typeof window.toggleSwarmRebuild === 'function' && window.toggleSwarmRebuild !== toggleSwarmRebuild) {
    window.toggleSwarmRebuild();
  } else if (window.__swarmRebuild && typeof window.__swarmRebuild.toggle === 'function') {
    window.__swarmRebuild.toggle();
  } else {
    console.warn('[Jarvis] Swarm Rebuild script chưa sẵn sàng.');
  }
}

function startSwarmRebuild() {
  if (typeof window.startSwarmRebuild === 'function' && window.startSwarmRebuild !== startSwarmRebuild) {
    window.startSwarmRebuild();
  } else if (window.__swarmRebuild && typeof window.__swarmRebuild.start === 'function') {
    window.__swarmRebuild.start();
  }
}

function stopSwarmRebuild() {
  if (typeof window.stopSwarmRebuild === 'function' && window.stopSwarmRebuild !== stopSwarmRebuild) {
    window.stopSwarmRebuild();
  } else if (window.__swarmRebuild && typeof window.__swarmRebuild.stop === 'function') {
    window.__swarmRebuild.stop(false);
  }
}

// Global shortcut Alt + Shift + S (Swarm Rebuild) & F9/F10 for text selected inside WebView
window.addEventListener('keydown', (e) => {
  if (e.altKey && e.shiftKey && (e.key === 'S' || e.key === 's')) {
    e.preventDefault();
    toggleSwarmRebuild();
    return;
  }
  if (e.key === 'F9' || e.key === 'F10') {
    const sel = window.getSelection ? window.getSelection().toString().trim() : '';
    if (sel && window.pywebview && window.pywebview.api) {
      e.preventDefault();
      if (e.key === 'F9' && window.pywebview.api.read_selected_text) {
        window.pywebview.api.read_selected_text(sel).catch(console.error);
      } else if (e.key === 'F10' && window.pywebview.api.translate_selected_text) {
        window.pywebview.api.translate_selected_text(sel).catch(console.error);
      }
    }
  }
});
// Jarvis Butler - Full Web Application & Tab Controller

let isListening = false;
let isPlaying = false;
let allChatMessages = [];

// ==================== TAB SWITCHING ====================
function switchTab(tabId) {
  // Hide all views
  document.querySelectorAll('.tab-view').forEach(el => el.classList.add('hidden'));

  // Show active view
  const target = document.getElementById(tabId);
  if (target) target.classList.remove('hidden');

  // Update sidebar active buttons
  document.querySelectorAll('.sidebar-nav-btn').forEach(btn => {
    if (btn.dataset.tab === tabId) {
      btn.style.background = 'var(--accent-grad)';
      btn.style.color = '#ffffff';
      btn.classList.remove('opacity-80');
      btn.classList.add('shadow-md');
    } else {
      btn.style.background = 'transparent';
      btn.style.color = 'inherit';
      btn.classList.add('opacity-80');
      btn.classList.remove('shadow-md');
    }
  });

  // Tab specific data fetching
  if (tabId === 'view-chat') {
    loadChatHistory();
  } else if (tabId === 'view-pc') {
    loadOpenWindows();
    loadInstalledApps();
  } else if (tabId === 'view-reminders') {
    loadRemindersView();
  } else if (tabId === 'view-settings') {
    loadSettingsView();
  }
}

// ==================== THEME CONTROLLER ====================
const THEME_DISPLAY_NAMES = {
  "sakura": "🌸 Sakura (Hồng Đào)",
  "citrus": "🍃 Citrus & Mint (Bạc Hà & Cam)",
  "sky": "☀️ Clear Sky (Bầu Trời Nắng Sáng)",
  "scandi": "🍯 Scandi Amber (Trắng & Vàng Mật)",
  "candy": "🦄 Candy Pastel (Kẹo Ngọt)",
  "ironman": "⚡ Arc Reactor (Iron Man Cyan)",
  "cybermint": "💎 Cyber Mint (Xanh Ngọc Đêm)",
  "nebula": "🌌 Nebula Cyberpunk (Tím Neon)",
  "titanium": "🕶️ Titanium Minimalist (Apple Dark)",
  "amber": "☕ Warm Amber (Cà Phê Trầm Ấm)",
  "obsidian_mauve": "🌌 Obsidian Mauve (Hồng Tro Huyền Bí)"
};

function setTheme(themeKey, displayName) {
  document.documentElement.setAttribute('data-theme', themeKey);
  const resolvedName = displayName || THEME_DISPLAY_NAMES[themeKey] || themeKey;
  const currentThemeName = document.getElementById('currentThemeName');
  if (currentThemeName) {
    currentThemeName.innerText = resolvedName;
  }
  localStorage.setItem('jarvis_theme_key', themeKey);
  localStorage.setItem('jarvis_theme_name', resolvedName);

  const themeDropdown = document.getElementById('themeDropdown');
  if (themeDropdown) themeDropdown.classList.add('hidden');

  if (window.pywebview && window.pywebview.api && window.pywebview.api.save_theme) {
    window.pywebview.api.save_theme(themeKey).catch(console.error);
  }
}

// ==================== CHAT HISTORY SYSTEM ====================
function renderMessageItem(msg, container) {
  const isUser = msg.sender === 'Bạn';
  const senderBg = isUser ? '#6366f1' : 'var(--accent-grad)';
  const avatarLetter = isUser ? 'B' : 'J';
  const timeStr = msg.created_at ? msg.created_at.split(' ')[1] || msg.created_at : '';

  const div = document.createElement('div');
  div.className = 'flex items-start gap-3 group';
  div.innerHTML = `
    <div class="w-8 h-8 rounded-xl text-white flex items-center justify-center font-bold text-xs flex-shrink-0 shadow" style="background: ${senderBg}">${avatarLetter}</div>
    <div class="p-3.5 rounded-2xl border leading-relaxed shadow-sm font-medium text-xs ${isUser ? 'ml-auto' : ''}" style="background: var(--input-bg); border-color: var(--card-border); max-width: 85%; white-space: pre-wrap;">
      <div class="flex items-center justify-between gap-4 mb-1">
        <span class="font-bold text-[11px]" style="color: var(--accent);">${msg.sender}</span>
        <span class="text-[10px] opacity-50">${timeStr}</span>
      </div>
      <div class="message-text">${msg.message}</div>
    </div>
  `;
  container.appendChild(div);
}

function loadChatHistory() {
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api.get_chat_history) return;

  window.pywebview.api.get_chat_history().then(messages => {
    allChatMessages = messages || [];
    const fullChatBox = document.getElementById('fullChatBox');
    const dashboardChatBox = document.getElementById('chatBox');

    if (fullChatBox) {
      fullChatBox.innerHTML = '';
      if (allChatMessages.length === 0) {
        fullChatBox.innerHTML = '<div class="text-center py-12 opacity-60">Chưa có tin nhắn nào trong lịch sử. Hãy bắt đầu trò chuyện!</div>';
      } else {
        allChatMessages.forEach(msg => renderMessageItem(msg, fullChatBox));
        fullChatBox.scrollTop = fullChatBox.scrollHeight;
      }
    }

    if (dashboardChatBox) {
      dashboardChatBox.innerHTML = '';
      const recent = allChatMessages.slice(-6);
      if (recent.length === 0) {
        dashboardChatBox.innerHTML = '<div class="opacity-60 italic text-xs">Chưa có cuộc trò chuyện nào. Hãy gõ hoặc nói với Jarvis!</div>';
      } else {
        recent.forEach(msg => renderMessageItem(msg, dashboardChatBox));
        dashboardChatBox.scrollTop = dashboardChatBox.scrollHeight;
      }
    }
  }).catch(console.error);
}

function appendSingleMessage(sender, text) {
  const newMsg = {
    sender: sender,
    message: text,
    created_at: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
  };
  allChatMessages.push(newMsg);

  const fullChatBox = document.getElementById('fullChatBox');
  const dashboardChatBox = document.getElementById('chatBox');

  if (fullChatBox) {
    renderMessageItem(newMsg, fullChatBox);
    fullChatBox.scrollTop = fullChatBox.scrollHeight;
  }
  if (dashboardChatBox) {
    renderMessageItem(newMsg, dashboardChatBox);
    dashboardChatBox.scrollTop = dashboardChatBox.scrollHeight;
  }
}

// Global hook called from Python
window.onJarvisResponse = function(response) {
  appendSingleMessage('Jarvis', response);
};

window.onVoiceState = function(state, label, color) {
  const micStatus = document.getElementById('micStatus');
  const micBtn = document.getElementById('micBtn');
  const fullMicBtn = document.getElementById('fullMicBtn');
  const liveLabel = document.getElementById('liveLabel');

  if (micStatus) {
    micStatus.innerText = label || state;
    if (color) micStatus.style.color = color;
  }
  if (liveLabel && label) liveLabel.innerText = label;

  if (state === 'Listening') {
    if (micBtn) micBtn.classList.add('mic-pulsing');
    if (fullMicBtn) {
      fullMicBtn.classList.add('animate-pulse', 'ring-2', 'ring-emerald-400');
      fullMicBtn.title = "Đang lắng nghe... Bấm để hủy";
    }
  } else if (state === 'Transcribing' || state === 'Thinking' || state === 'Speaking') {
    if (micBtn) micBtn.classList.add('mic-pulsing');
    if (fullMicBtn) {
      fullMicBtn.classList.add('animate-pulse');
      fullMicBtn.title = label;
    }
  } else {
    if (micBtn) micBtn.classList.remove('mic-pulsing');
    if (fullMicBtn) {
      fullMicBtn.classList.remove('animate-pulse', 'ring-2', 'ring-emerald-400');
      fullMicBtn.title = "Bật micro";
    }
  }
};

window.onStatsUpdate = function(stats) {
  if (!stats) return;
  if (stats.greeting) {
    const greetingText = document.getElementById('greetingText');
    if (greetingText) greetingText.innerText = stats.greeting;
  }
  if (stats.cpu_ram) {
    const kpiCpu = document.getElementById('kpiCpu');
    if (kpiCpu) kpiCpu.innerText = stats.cpu_ram;
  }
  if (stats.brightness !== undefined) {
    const slider = document.getElementById('slider');
    const brightNum = document.getElementById('brightNum');
    const kpiBright = document.getElementById('kpiBright');
    const pcBrightSlider = document.getElementById('pcBrightSlider');
    const pcBrightNum = document.getElementById('pcBrightNum');

    if (slider) slider.value = stats.brightness;
    if (brightNum) brightNum.innerText = stats.brightness + '%';
    if (kpiBright) kpiBright.innerText = stats.brightness + '%';
    if (pcBrightSlider) pcBrightSlider.value = stats.brightness;
    if (pcBrightNum) pcBrightNum.innerText = stats.brightness + '%';
  }
  if (stats.reminders_count !== undefined) {
    const kpiReminders = document.getElementById('kpiReminders');
    if (kpiReminders) kpiReminders.innerText = stats.reminders_count + ' việc chờ';
  }
  if (stats.weather_summary) {
    const weatherDesc = document.getElementById('weatherDesc');
    const weatherTemp = document.getElementById('weatherTemp');
    const weatherLocation = document.getElementById('weatherLocation');
    const weatherUvBadge = document.getElementById('weatherUvBadge');

    if (weatherDesc) weatherDesc.innerText = stats.weather_summary.desc;
    if (weatherTemp) weatherTemp.innerText = stats.weather_summary.temp + '°C';
    if (weatherLocation && stats.weather_summary.city) {
      weatherLocation.innerText = `${stats.weather_summary.city} • Độ ẩm ${stats.weather_summary.humidity || 65}%`;
    }
    if (weatherUvBadge && stats.weather_summary.uv_index !== undefined) {
      weatherUvBadge.innerText = `UV: ${stats.weather_summary.uv_index} (${stats.weather_summary.uv_level || 'Thấp'})`;
    }
  }
};

// ==================== WINDOWS & PC CONTROLS ====================
function loadOpenWindows() {
  const container = document.getElementById('windowsListContainer');
  if (!container || !window.pywebview || !window.pywebview.api || !window.pywebview.api.get_open_windows) return;

  container.innerHTML = '<p class="opacity-60 italic">Đang quét các cửa sổ đang mở...</p>';
  window.pywebview.api.get_open_windows().then(res => {
    const wins = (res && res.windows) ? res.windows : [];
    container.innerHTML = '';
    if (wins.length === 0) {
      container.innerHTML = '<p class="opacity-60 italic">Không tìm thấy cửa sổ ứng dụng nào đang mở.</p>';
      return;
    }

    wins.slice(0, 15).forEach(w => {
      const row = document.createElement('div');
      row.className = 'p-3 rounded-2xl border flex items-center justify-between gap-3 shadow-sm hover:scale-101 transition';
      row.style.background = 'var(--input-bg)';
      row.style.borderColor = 'var(--card-border)';
      row.innerHTML = `
        <div class="truncate flex-1">
          <p class="font-bold truncate text-xs">${w.title}</p>
          <p class="text-[10px] opacity-60">${w.process || 'Ứng dụng'} (PID: ${w.pid || 'N/A'})</p>
        </div>
        <div class="flex items-center gap-1.5 flex-shrink-0">
          <button onclick="pyFocusWindow('${w.title.replace(/'/g, "\\'")}')" class="px-3 py-1 rounded-xl text-white font-bold text-[10px] shadow" style="background: var(--accent-grad);">
            Chuyển tới
          </button>
          <button onclick="pyCloseApp('${(w.process || w.title).replace(/'/g, "\\'")}')" class="px-2.5 py-1 rounded-xl border font-bold text-[10px] text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40" style="border-color: var(--card-border);">
            Đóng
          </button>
        </div>
      `;
      container.appendChild(row);
    });
  }).catch(console.error);
}

function pyFocusWindow(title) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.focus_window) {
    window.pywebview.api.focus_window(title).then(res => {
      if (res && res.message) appendSingleMessage('Jarvis', res.message);
    }).catch(console.error);
  }
}

function pyCloseApp(name) {
  if (!confirm(`Bạn có chắc muốn đóng ứng dụng '${name}' không?`)) return;
  if (window.pywebview && window.pywebview.api && window.pywebview.api.close_application) {
    window.pywebview.api.close_application(name).then(res => {
      appendSingleMessage('Jarvis', (res && res.message) ? res.message : `Đã đóng ${name}`);
      setTimeout(loadOpenWindows, 1000);
    }).catch(console.error);
  }
}

let cachedInstalledApps = [];

function renderInstalledAppsList(apps) {
  const container = document.getElementById('installedAppsContainer');
  if (!container) return;
  container.innerHTML = '';

  if (!apps || apps.length === 0) {
    container.innerHTML = '<p class="opacity-60 italic col-span-full py-4 text-center">Không tìm thấy ứng dụng nào khớp với từ khóa. Hãy nhấn "🔄 Quét & Cập nhật mới".</p>';
    return;
  }

  const sourceLabels = {
    allowlist: '⭐ Ưu tiên',
    windows_builtin: '🪟 Hệ thống',
    windows_uwp: '🛍️ Windows App',
    start_menu: '📂 Start Menu',
    desktop: '🖥️ Desktop',
    registry_app_paths: '⚙️ App Paths',
    registry_installed: '💿 Đã cài đặt',
    programs_dir: '📁 Programs'
  };

  apps.slice(0, 120).forEach(app => {
    const card = document.createElement('div');
    card.className = 'p-3 rounded-2xl border flex items-center justify-between gap-2.5 shadow-sm hover:scale-101 transition';
    card.style.background = 'var(--input-bg)';
    card.style.borderColor = 'var(--card-border)';
    const safeName = (app.name || '').replace(/'/g, "\\'").replace(/"/g, '&quot;');
    const srcTag = sourceLabels[app.source] || '📦 Ứng dụng';

    card.innerHTML = `
      <div class="truncate flex-1">
        <p class="font-bold truncate text-xs" title="${safeName}">${app.name}</p>
        <p class="text-[10px] opacity-60 truncate">${srcTag}</p>
      </div>
      <button onclick="pyLaunchApp('${safeName}')" class="px-3 py-1.5 rounded-xl text-white font-bold text-[10px] shadow hover:opacity-90 flex-shrink-0" style="background: var(--accent-grad);">
        ▶ Mở
      </button>
    `;
    container.appendChild(card);
  });
}

function loadInstalledApps(query = '', forceRefresh = false) {
  const container = document.getElementById('installedAppsContainer');
  const badge = document.getElementById('installedAppsCountBadge');
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api.get_installed_apps) return;

  if (container && forceRefresh) {
    container.innerHTML = '<p class="opacity-60 italic col-span-full py-4 text-center">⏳ Đang quét toàn bộ ứng dụng trên máy...</p>';
  }

  window.pywebview.api.get_installed_apps(query, forceRefresh).then(res => {
    const apps = (res && res.apps) ? res.apps : [];
    if (!query) {
      cachedInstalledApps = apps;
    }
    const total = (res && res.total_discovered) ? res.total_discovered : apps.length;
    if (badge) {
      badge.innerText = `📦 ${total} ứng dụng`;
    }
    renderInstalledAppsList(apps);
  }).catch(console.error);
}

function pyLaunchApp(appName) {
  if (!appName) return;
  if (window.pywebview && window.pywebview.api && window.pywebview.api.launch_app) {
    window.pywebview.api.launch_app(appName).then(res => {
      const msg = (res && res.message) ? res.message : ((res && res.error) ? `❌ ${res.error}` : `Đã mở ${appName}`);
      appendSingleMessage('Jarvis', msg);
    }).catch(console.error);
  }
}

function triggerSystemScan() {
  const headerBtn = document.getElementById('quickSystemScanBtn');
  const headerIcon = document.getElementById('quickSystemScanIcon');
  const headerLabel = document.getElementById('quickSystemScanLabel');
  const pcBtn = document.getElementById('pcScanAppsBtn');

  if (headerBtn) headerBtn.disabled = true;
  if (pcBtn) {
    pcBtn.disabled = true;
    pcBtn.innerHTML = '<span>⏳</span> Đang quét toàn máy...';
  }
  if (headerIcon) headerIcon.innerText = '⏳';
  if (headerLabel) headerLabel.innerText = 'Đang quét máy...';

  if (window.pywebview && window.pywebview.api && window.pywebview.api.scan_system_capabilities) {
    window.pywebview.api.scan_system_capabilities().then(res => {
      if (res && res.message) {
        appendSingleMessage('Jarvis', res.message);
      }
      if (res && res.apps) {
        cachedInstalledApps = res.apps;
        const badge = document.getElementById('installedAppsCountBadge');
        if (badge) badge.innerText = `📦 ${res.total_apps || res.apps.length} ứng dụng`;
        renderInstalledAppsList(res.apps);
      } else {
        loadInstalledApps('', true);
      }
    }).catch(err => {
      appendSingleMessage('Jarvis', '❌ Lỗi khi quét hệ thống: ' + err);
    }).finally(() => {
      if (headerBtn) headerBtn.disabled = false;
      if (pcBtn) {
        pcBtn.disabled = false;
        pcBtn.innerHTML = '<span>🔄</span> Quét & Cập nhật mới';
      }
      if (headerIcon) headerIcon.innerText = '🔄';
      if (headerLabel) headerLabel.innerText = 'Cập nhật & Quét máy';
    });
  } else {
    setTimeout(() => {
      if (headerBtn) headerBtn.disabled = false;
      if (headerIcon) headerIcon.innerText = '🔄';
      if (headerLabel) headerLabel.innerText = 'Cập nhật & Quét máy';
    }, 600);
  }
}

function pyMedia(action) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.media_control) {
    window.pywebview.api.media_control(action).then(res => {
      if (res && res.message) appendSingleMessage('Jarvis', res.message);
    }).catch(console.error);
  }
}

function pyPlayYoutubeQuick() {
  const input = document.getElementById('ytQuickQueryInput');
  const btn = document.getElementById('ytQuickPlayBtn');
  if (!input) return;
  const q = input.value.trim();
  if (!q) return;

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span>⏳</span> Đang mở YouTube...';
  }

  if (window.pywebview && window.pywebview.api && window.pywebview.api.play_youtube_video) {
    window.pywebview.api.play_youtube_video(q).then(res => {
      if (res && res.message) {
        appendSingleMessage('Jarvis', res.message);
      }
      input.value = '';
    }).catch(err => {
      appendSingleMessage('Jarvis', '❌ Lỗi mở YouTube: ' + err);
    }).finally(() => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<span>🎵</span> Mở Chrome & Phát Ngay';
      }
    });
  }
}

function setBrightPreset(val) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.set_brightness) {
    window.pywebview.api.set_brightness(val).then(() => {
      window.onStatsUpdate({ brightness: val });
    }).catch(console.error);
  }
}

// ==================== REMINDERS CONTROLLER ====================
function loadRemindersView() {
  const fullContainer = document.getElementById('fullRemindersList');
  const quickContainer = document.getElementById('quickRemindersList');
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api.get_reminders) return;

  window.pywebview.api.get_reminders().then(res => {
    const rems = (res && res.reminders) ? res.reminders : [];
    if (fullContainer) {
      fullContainer.innerHTML = '';
      if (rems.length === 0) {
        fullContainer.innerHTML = '<div class="opacity-60 italic text-xs py-4 text-center">Không có lịch nhắc việc hoặc hẹn giờ nào đang chờ.</div>';
      } else {
        rems.forEach(r => {
          const item = document.createElement('div');
          item.className = 'p-3.5 rounded-2xl border flex items-center justify-between shadow-sm';
          item.style.background = 'var(--input-bg)';
          item.style.borderColor = 'var(--card-border)';
          item.innerHTML = `
            <div class="flex items-center gap-3">
              <span class="text-base">🔔</span>
              <div>
                <p class="font-bold text-xs">${r.message}</p>
                <p class="text-[11px] font-semibold" style="color: var(--accent);">⏰ Báo lúc: ${r.time} (${r.status || 'đang chờ'})</p>
              </div>
            </div>
            <button onclick="pyCancelReminder(${r.id})" class="px-3 py-1 rounded-xl border text-[10px] font-bold text-rose-500 hover:bg-rose-50" style="border-color: var(--card-border);">
              Hủy
            </button>
          `;
          fullContainer.appendChild(item);
        });
      }
    }

    if (quickContainer) {
      quickContainer.innerHTML = '';
      if (rems.length === 0) {
        quickContainer.innerHTML = '<div class="opacity-60 italic text-xs">Hiện không có việc nào đang chờ.</div>';
      } else {
        rems.slice(0, 3).forEach(r => {
          const item = document.createElement('div');
          item.className = 'p-3 rounded-2xl border flex items-center justify-between shadow-sm';
          item.style.background = 'var(--input-bg)';
          item.style.borderColor = 'var(--card-border)';
          item.innerHTML = `
            <div>
              <p class="font-bold text-xs">${r.message}</p>
              <p class="text-[11px] font-semibold" style="color: var(--accent);">⏰ ${r.time}</p>
            </div>
            <button onclick="pyCancelReminder(${r.id})" class="text-[10px] text-rose-500 font-bold hover:underline">Hủy</button>
          `;
          quickContainer.appendChild(item);
        });
      }
    }
  }).catch(console.error);
}

function pyCancelReminder(id) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.cancel_reminder) {
    window.pywebview.api.cancel_reminder(id).then(res => {
      appendSingleMessage('Jarvis', (res && res.message) ? res.message : `Đã hủy lịch nhắc #${id}`);
      loadRemindersView();
    }).catch(console.error);
  }
}

// ==================== SETTINGS & TTS CONTROLLER ====================
function updateTtsUI(enabled) {
  const icon = document.getElementById('quickTtsIcon');
  const label = document.getElementById('quickTtsLabel');
  const settingsToggle = document.getElementById('settingsTtsToggle');

  if (icon) icon.innerText = enabled ? '🔊' : '🔇';
  if (label) label.innerText = enabled ? 'Giọng đọc: Bật' : 'Giọng đọc: Tắt';
  if (settingsToggle) settingsToggle.checked = !!enabled;
}

function toggleQuickTts() {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.toggle_tts) {
    window.pywebview.api.toggle_tts().then(res => {
      const enabled = res && res.tts_enabled;
      updateTtsUI(enabled);
      const msg = enabled ? 'Đã bật phản hồi bằng giọng nói.' : 'Đã tắt phản hồi bằng giọng nói (chế độ im lặng).';
      appendSingleMessage('Jarvis', msg);
    }).catch(console.error);
  }
}

function loadSettingsView() {
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api.get_settings) {
    const themesGrid = document.getElementById('settingsThemesGrid');
    if (themesGrid && Object.keys(THEME_DISPLAY_NAMES).length > 0) {
      themesGrid.innerHTML = '';
      const currentTheme = document.documentElement.getAttribute('data-theme') || 'sakura';
      Object.entries(THEME_DISPLAY_NAMES).forEach(([key, name]) => {
        const isActive = key === currentTheme;
        const card = document.createElement('button');
        card.className = `p-3.5 rounded-2xl border text-left flex items-center justify-between transition hover:scale-102 ${isActive ? 'ring-2 font-bold shadow-md' : 'opacity-85 hover:opacity-100'}`;
        card.style.background = 'var(--input-bg)';
        card.style.borderColor = isActive ? 'var(--accent)' : 'var(--card-border)';
        card.innerHTML = `
          <div class="flex items-center gap-3">
            <span class="w-3.5 h-3.5 rounded-full shadow" style="background: var(--accent);"></span>
            <div>
              <p class="font-bold text-xs">${name}</p>
              <p class="text-[10px] opacity-60">ID: ${key}</p>
            </div>
          </div>
          ${isActive ? '<span class="px-2 py-0.5 rounded-full text-[10px] text-white font-bold" style="background: var(--accent-grad);">Đang dùng</span>' : '<span class="text-[11px] opacity-60">Áp dụng →</span>'}
        `;
        card.onclick = () => {
          setTheme(key, name);
          loadSettingsView();
        };
        themesGrid.appendChild(card);
      });
    }
    return;
  }

  window.pywebview.api.get_settings().then(data => {
    if (!data) return;

    // 1. Cập nhật toggle TTS & Wake Word
    updateTtsUI(data.tts_enabled);
    const wakeToggle = document.getElementById('settingsWakeToggle');
    if (wakeToggle && typeof data.wake_enabled === 'boolean') {
      wakeToggle.checked = data.wake_enabled;
    }

    // 2. Điền danh sách giọng đọc vào selector
    const voiceSelect = document.getElementById('settingsVoiceSelect');
    if (voiceSelect && data.available_voices) {
      voiceSelect.innerHTML = '';
      data.available_voices.forEach(v => {
        const opt = document.createElement('option');
        const val = v.name || v.id;
        opt.value = val;
        opt.textContent = v.display_name || v.name;
        if (val === data.voice_name || (v.id && v.id === data.voice_name)) {
          opt.selected = true;
        }
        voiceSelect.appendChild(opt);
      });
    }

    // 3. Hiển thị danh sách Theme Studio
    const themesGrid = document.getElementById('settingsThemesGrid');
    if (themesGrid && data.themes_list) {
      themesGrid.innerHTML = '';
      const currentTheme = document.documentElement.getAttribute('data-theme') || data.theme || 'sakura';

      data.themes_list.forEach(t => {
        const isActive = t.key === currentTheme;
        const card = document.createElement('button');
        card.className = `p-3.5 rounded-2xl border text-left flex items-center justify-between transition hover:scale-102 ${isActive ? 'ring-2 font-bold shadow-md' : 'opacity-85 hover:opacity-100'}`;
        card.style.background = 'var(--input-bg)';
        card.style.borderColor = isActive ? 'var(--accent)' : 'var(--card-border)';

        card.innerHTML = `
          <div class="flex items-center gap-3">
            <span class="w-3.5 h-3.5 rounded-full shadow" style="background: var(--accent);"></span>
            <div>
              <p class="font-bold text-xs">${t.name}</p>
              <p class="text-[10px] opacity-60">ID: ${t.key}</p>
            </div>
          </div>
          ${isActive ? '<span class="px-2 py-0.5 rounded-full text-[10px] text-white font-bold" style="background: var(--accent-grad);">Đang dùng</span>' : '<span class="text-[11px] opacity-60">Áp dụng →</span>'}
        `;

        card.onclick = () => {
          setTheme(t.key, t.name);
          loadSettingsView();
        };

        themesGrid.appendChild(card);
      });
    }

    // 4. Cập nhật thông tin Tài khoản Google AI & Model Gemini
    const badge = document.getElementById('googleAccountBadge');
    const keyInput = document.getElementById('settingsApiKeyInput');
    const routingSelect = document.getElementById('settingsRoutingModeSelect');
    const modelSelect = document.getElementById('settingsGeminiModelSelect');
    const sysModel = document.getElementById('sysInfoModelName');
    const sysRouting = document.getElementById('sysInfoRoutingMode');

    if (badge) {
      if (data.has_api_key) {
        badge.innerText = `● Đã liên kết (${data.api_key_masked || 'Active'})`;
        badge.className = 'px-3 py-1 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-500 border border-emerald-500/30';
      } else {
        badge.innerText = '○ Chưa có khóa Google AI';
        badge.className = 'px-3 py-1 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-500 border border-amber-500/30';
      }
    }
    if (keyInput && data.api_key_masked) {
      keyInput.placeholder = `Đang dùng khóa: ${data.api_key_masked} (Dán khóa mới nếu muốn đổi)`;
    }
    if (routingSelect && data.routing_mode) {
      routingSelect.value = data.routing_mode;
    }
    if (modelSelect && data.available_models) {
      modelSelect.innerHTML = '';
      data.available_models.forEach(m => {
        const opt = document.createElement('option');
        opt.value = m.id;
        opt.textContent = m.name;
        if (m.id === data.gemini_model) {
          opt.selected = true;
        }
        modelSelect.appendChild(opt);
      });
    }
    if (sysModel && data.gemini_model) {
      sysModel.innerText = data.gemini_model;
    }
    if (sysRouting && data.routing_mode) {
      sysRouting.innerText = data.routing_mode === 'auto' ? 'Smart Auto-Routing' : 'Manual Fixed Model';
    }
  }).catch(console.error);
}

// ==================== INTERACTIVE CONFIRMATION MODAL & REACT PROGRESS ====================
let currentConfirmReqId = null;

function showConfirmModal(payload) {
  if (!payload || !payload.id) return;
  currentConfirmReqId = payload.id;
  const modal = document.getElementById('confirmActionModal');
  const toolEl = document.getElementById('confirmModalToolName');
  const argsEl = document.getElementById('confirmModalArgs');
  if (toolEl) toolEl.innerText = payload.tool || 'unknown_tool';
  if (argsEl) argsEl.innerText = JSON.stringify(payload.arguments || {}, null, 2);
  if (modal) modal.classList.remove('hidden');
}

function resolveConfirmModal(approved) {
  const modal = document.getElementById('confirmActionModal');
  if (modal) modal.classList.add('hidden');
  const reqId = currentConfirmReqId;
  currentConfirmReqId = null;
  if (reqId && window.pywebview && window.pywebview.api && window.pywebview.api.resolve_confirmation) {
    window.pywebview.api.resolve_confirmation(reqId, Boolean(approved)).catch(console.error);
  }
}

function onAgentProgress(statusText) {
  const voiceStatusText = document.getElementById('voiceStatusText');
  if (voiceStatusText && statusText) {
    voiceStatusText.innerText = statusText;
  }
}

// Ensure globally accessible
window.switchTab = switchTab;
window.setTheme = setTheme;
window.toggleQuickTts = toggleQuickTts;
window.loadSettingsView = loadSettingsView;
window.showConfirmModal = showConfirmModal;
window.resolveConfirmModal = resolveConfirmModal;
window.onAgentProgress = onAgentProgress;
window.triggerSystemScan = triggerSystemScan;
window.pyLaunchApp = pyLaunchApp;
window.loadInstalledApps = loadInstalledApps;
window.pyPlayYoutubeQuick = pyPlayYoutubeQuick;

// ==================== DOM READY INITIALIZATION ====================
document.addEventListener('DOMContentLoaded', () => {
  // Restore theme
  const currentDocTheme = document.documentElement.getAttribute('data-theme');
  const savedKey = currentDocTheme || localStorage.getItem('jarvis_theme_key') || 'sakura';
  const savedName = THEME_DISPLAY_NAMES[savedKey] || localStorage.getItem('jarvis_theme_name') || '🌸 Sakura (Hồng Đào)';
  setTheme(savedKey, savedName);

  // Theme Dropdown Toggle
  const themeBtn = document.getElementById('themeMenuBtn');
  const themeDropdown = document.getElementById('themeDropdown');
  if (themeBtn && themeDropdown) {
    themeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      themeDropdown.classList.toggle('hidden');
    });
    document.addEventListener('click', () => {
      if (!themeDropdown.classList.contains('hidden')) themeDropdown.classList.add('hidden');
    });
    themeDropdown.addEventListener('click', (e) => e.stopPropagation());
  }

  // Dual Sliders
  const slider = document.getElementById('slider');
  const pcBrightSlider = document.getElementById('pcBrightSlider');

  function handleBrightInput(e) {
    const val = parseInt(e.target.value, 10);
    window.onStatsUpdate({ brightness: val });
  }

  function handleBrightChange(e) {
    const val = parseInt(e.target.value, 10);
    setBrightPreset(val);
  }

  if (slider) {
    slider.addEventListener('input', handleBrightInput);
    slider.addEventListener('change', handleBrightChange);
  }
  if (pcBrightSlider) {
    pcBrightSlider.addEventListener('input', handleBrightInput);
    pcBrightSlider.addEventListener('change', handleBrightChange);
  }

  // Mic Buttons
  function handleMicToggle() {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.toggle_mic) {
      window.pywebview.api.toggle_mic().catch(console.error);
    } else {
      isListening = !isListening;
      window.onVoiceState(isListening ? 'Listening' : 'Idle', isListening ? 'Đang lắng nghe...' : 'Sẵn sàng');
    }
  }

  const micBtn = document.getElementById('micBtn');
  const fullMicBtn = document.getElementById('fullMicBtn');
  if (micBtn) micBtn.addEventListener('click', handleMicToggle);
  if (fullMicBtn) fullMicBtn.addEventListener('click', handleMicToggle);

  // Music Button
  const musicBtn = document.getElementById('musicBtn');
  const musicStatus = document.getElementById('musicStatus');
  if (musicBtn) {
    musicBtn.addEventListener('click', () => {
      isPlaying = !isPlaying;
      musicBtn.innerText = isPlaying ? "Dừng" : "Phát";
      if (musicStatus) musicStatus.innerText = isPlaying ? "Đang phát nhạc" : "Đang tạm dừng";
      pyMedia('play_pause');
    });
  }

  // Quick Controls
  const minimizeBtn = document.getElementById('minimizeBtn');
  if (minimizeBtn) {
    minimizeBtn.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.minimize_desktop) {
        window.pywebview.api.minimize_desktop().catch(console.error);
      }
    });
  }

  const cleanClipBtn = document.getElementById('cleanClipBtn');
  if (cleanClipBtn) {
    cleanClipBtn.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.clean_clipboard) {
        window.pywebview.api.clean_clipboard().then(res => {
          appendSingleMessage('Jarvis', res.message || 'Đã làm sạch clipboard!');
        }).catch(console.error);
      }
    });
  }

  const organizeBtn = document.getElementById('organizeBtn');
  if (organizeBtn) {
    organizeBtn.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.organize_downloads) {
        window.pywebview.api.organize_downloads().then(res => {
          appendSingleMessage('Jarvis', res.message || 'Đã dọn dẹp thư mục Downloads!');
        }).catch(console.error);
      }
    });
  }

  // Sending message (from Dashboard or Full Chat)
  function doSendMessage(inputEl) {
    if (!inputEl) return;
    const q = inputEl.value.trim();
    if (!q) return;

    appendSingleMessage('Bạn', q);
    inputEl.value = '';

    // Check voice/text theme change
    const lower = q.toLowerCase();

    // Check Swarm Rebuild command
    if (lower.includes('swarm') || lower.includes('rebuild') || lower.includes('tái tạo giao diện') || lower.includes('tái tạo')) {
      toggleSwarmRebuild();
      setTimeout(() => appendSingleMessage('Jarvis', '✨ Đang kích hoạt hiệu ứng bầy chuột Swarm Rebuild tái tạo giao diện (Nhấn Esc hoặc Alt+Shift+S để bật/tắt)!'), 300);
      return;
    }
    if (lower.includes('iron man') || lower.includes('arc reactor')) {
      setTheme('ironman', '⚡ Arc Reactor (Iron Man Cyan)');
      setTimeout(() => appendSingleMessage('Jarvis', 'Đã chuyển sang giao diện Arc Reactor (Iron Man)!'), 300);
      return;
    }
    if (lower.includes('sakura') || lower.includes('hồng đào')) {
      setTheme('sakura', '🌸 Sakura (Hồng Đào)');
      setTimeout(() => appendSingleMessage('Jarvis', 'Đã chuyển sang giao diện Sakura Hồng Đào!'), 300);
      return;
    }
    if (lower.includes('citrus') || lower.includes('bạc hà') || lower.includes('cam tươi')) {
      setTheme('citrus', '🍃 Citrus & Mint (Bạc Hà & Cam)');
      setTimeout(() => appendSingleMessage('Jarvis', 'Đã chuyển sang giao diện Citrus & Mint mát lạnh!'), 300);
      return;
    }
    if (lower.includes('sky') || lower.includes('bầu trời')) {
      setTheme('sky', '☀️ Clear Sky (Bầu Trời Nắng Sáng)');
      setTimeout(() => appendSingleMessage('Jarvis', 'Đã chuyển sang giao diện Clear Sky trong trẻo!'), 300);
      return;
    }
    if (lower.includes('obsidian') || lower.includes('hồng tro') || lower.includes('mauve')) {
      setTheme('obsidian_mauve', '🌌 Obsidian Mauve (Hồng Tro Huyền Bí)');
      setTimeout(() => appendSingleMessage('Jarvis', 'Đã chuyển sang giao diện Obsidian Mauve (Hồng Tro Huyền Bí)!'), 300);
      return;
    }
    if (lower.includes('cyber') || lower.includes('mint')) {
      setTheme('cybermint', '💎 Cyber Mint (Xanh Ngọc Đêm)');
      setTimeout(() => appendSingleMessage('Jarvis', 'Đã chuyển sang giao diện Cyber Mint dịu mắt!'), 300);
      return;
    }

    // Call Python backend
    if (window.pywebview && window.pywebview.api && window.pywebview.api.send_message) {
      window.pywebview.api.send_message(q).then(resp => {
        if (resp) appendSingleMessage('Jarvis', resp);
        loadRemindersView();
      }).catch(err => {
        appendSingleMessage('Jarvis', 'Lỗi: ' + err);
      });
    } else {
      setTimeout(() => {
        appendSingleMessage('Jarvis', `Đã nhận yêu cầu: "${q}". Tôi đang xử lý tức thì cho bạn!`);
      }, 400);
    }
  }

  const chatInput = document.getElementById('chatInput');
  const sendBtn = document.getElementById('sendBtn');
  if (sendBtn && chatInput) {
    sendBtn.addEventListener('click', () => doSendMessage(chatInput));
    chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') doSendMessage(chatInput);
    });
  }

  const fullChatInput = document.getElementById('fullChatInput');
  const fullSendBtn = document.getElementById('fullSendBtn');
  if (fullSendBtn && fullChatInput) {
    fullSendBtn.addEventListener('click', () => doSendMessage(fullChatInput));
    fullChatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') doSendMessage(fullChatInput);
    });
  }

  // Suggestion chips
  document.querySelectorAll('.chip').forEach(c => {
    c.addEventListener('click', () => {
      const txt = c.innerText.replace(/^[^\s]+\s/, '');
      if (chatInput) {
        chatInput.value = txt;
        doSendMessage(chatInput);
      }
    });
  });

  // Search Chat Filter
  const searchChatInput = document.getElementById('searchChatInput');
  const installedAppsSearchInput = document.getElementById('installedAppsSearchInput');
  const ytQuickQueryInput = document.getElementById('ytQuickQueryInput');
  if (ytQuickQueryInput) {
    ytQuickQueryInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') pyPlayYoutubeQuick();
    });
  }
  if (installedAppsSearchInput) {
    installedAppsSearchInput.addEventListener('input', (e) => {
      const q = (e.target.value || '').trim().toLowerCase();
      if (!q && cachedInstalledApps.length > 0) {
        renderInstalledAppsList(cachedInstalledApps);
        return;
      }
      if (cachedInstalledApps.length > 0) {
        const filtered = cachedInstalledApps.filter(a => (a.name || '').toLowerCase().includes(q) || (a.source || '').toLowerCase().includes(q));
        renderInstalledAppsList(filtered);
      } else {
        loadInstalledApps(q, false);
      }
    });
  }
  if (searchChatInput) {
    searchChatInput.addEventListener('input', (e) => {
      const term = e.target.value.toLowerCase().trim();
      const fullChatBox = document.getElementById('fullChatBox');
      if (!fullChatBox) return;

      fullChatBox.innerHTML = '';
      const filtered = term ? allChatMessages.filter(m => m.message.toLowerCase().includes(term) || m.sender.toLowerCase().includes(term)) : allChatMessages;

      if (filtered.length === 0) {
        fullChatBox.innerHTML = '<div class="text-center py-12 opacity-60">Không tìm thấy tin nhắn nào khớp với từ khóa tìm kiếm.</div>';
      } else {
        filtered.forEach(msg => renderMessageItem(msg, fullChatBox));
      }
    });
  }

  // Clear Chat History
  const clearHistoryBtn = document.getElementById('clearHistoryBtn');
  if (clearHistoryBtn) {
    clearHistoryBtn.addEventListener('click', () => {
      if (!confirm('Bạn có chắc muốn xóa toàn bộ lịch sử đàm thoại không? Thao tác này không thể hoàn tác.')) return;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.clear_chat_history) {
        window.pywebview.api.clear_chat_history().then(() => {
          allChatMessages = [];
          const fullChatBox = document.getElementById('fullChatBox');
          const dashboardChatBox = document.getElementById('chatBox');
          if (fullChatBox) fullChatBox.innerHTML = '<div class="text-center py-12 opacity-60">Lịch sử đàm thoại đã được xóa sạch.</div>';
          if (dashboardChatBox) dashboardChatBox.innerHTML = '<div class="opacity-60 italic text-xs">Chưa có cuộc trò chuyện nào.</div>';
        }).catch(console.error);
      }
    });
  }

  // Export Chat
  const exportChatBtn = document.getElementById('exportChatBtn');
  if (exportChatBtn) {
    exportChatBtn.addEventListener('click', () => {
      if (allChatMessages.length === 0) return alert('Chưa có tin nhắn nào để sao chép.');
      const exportText = allChatMessages.map(m => `[${m.created_at || ''}] ${m.sender}:\n${m.message}\n`).join('\n---\n');
      navigator.clipboard.writeText(exportText).then(() => {
        alert('Đã sao chép toàn bộ lịch sử đàm thoại vào Clipboard!');
      }).catch(() => {
        alert('Không thể truy cập Clipboard.');
      });
    });
  }

  // Add Reminder Form
  const addRemBtn = document.getElementById('addRemBtn');
  const remMessageInput = document.getElementById('remMessageInput');
  const remTimeInput = document.getElementById('remTimeInput');
  if (addRemBtn && remMessageInput && remTimeInput) {
    addRemBtn.addEventListener('click', () => {
      const msg = remMessageInput.value.trim();
      const timeStr = remTimeInput.value.trim();
      if (!msg || !timeStr) return alert('Vui lòng nhập cả nội dung và thời gian nhắc việc.');

      if (window.pywebview && window.pywebview.api && window.pywebview.api.set_reminder) {
        window.pywebview.api.set_reminder(msg, timeStr).then(res => {
          appendSingleMessage('Jarvis', (res && res.notification) ? res.notification : (res.message || 'Đã đặt nhắc việc thành công!'));
          remMessageInput.value = '';
          remTimeInput.value = '';
          loadRemindersView();
        }).catch(err => alert('Lỗi đặt nhắc việc: ' + err));
      }
    });
  }

  // Settings TTS toggle switch listener
  const settingsTtsToggle = document.getElementById('settingsTtsToggle');
  if (settingsTtsToggle) {
    settingsTtsToggle.addEventListener('change', (e) => {
      const isChecked = e.target.checked;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_settings) {
        window.pywebview.api.save_settings({ tts_enabled: isChecked }).then(() => {
          updateTtsUI(isChecked);
        }).catch(console.error);
      }
    });
  }

  // Settings Wake Word ("Hey Jarvis") toggle switch listener
  const settingsWakeToggle = document.getElementById('settingsWakeToggle');
  if (settingsWakeToggle) {
    settingsWakeToggle.addEventListener('change', (e) => {
      const isChecked = e.target.checked;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_settings) {
        window.pywebview.api.save_settings({ wake_enabled: isChecked }).then(() => {
          appendSingleMessage('Jarvis', isChecked ? '🎙️ Đã bật chế độ gọi rảnh tay ("Hey Jarvis" / "Jarvis").' : '🔇 Đã tắt chế độ gọi rảnh tay.');
        }).catch(console.error);
      }
    });
  }

  // Settings Voice select listener
  const settingsVoiceSelect = document.getElementById('settingsVoiceSelect');
  if (settingsVoiceSelect) {
    settingsVoiceSelect.addEventListener('change', (e) => {
      const selectedVoice = e.target.value;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_settings) {
        window.pywebview.api.save_settings({ voice_name: selectedVoice }).then(() => {
          appendSingleMessage('Jarvis', `Đã cập nhật giọng đọc thành: ${selectedVoice}`);
        }).catch(console.error);
      }
    });
  }

  // Test Voice Button
  const testVoiceBtn = document.getElementById('testVoiceBtn');
  if (testVoiceBtn) {
    testVoiceBtn.addEventListener('click', () => {
      const voiceSelect = document.getElementById('settingsVoiceSelect');
      const voiceName = voiceSelect ? voiceSelect.value : '';
      if (!voiceName) return;

      testVoiceBtn.innerText = '🔊 Đang phát...';
      testVoiceBtn.disabled = true;

      if (window.pywebview && window.pywebview.api && window.pywebview.api.test_voice) {
        window.pywebview.api.test_voice(voiceName).then(() => {
          setTimeout(() => {
            testVoiceBtn.innerText = '🔊 Thử giọng';
            testVoiceBtn.disabled = false;
          }, 2500);
        }).catch(err => {
          testVoiceBtn.innerText = '🔊 Thử giọng';
          testVoiceBtn.disabled = false;
          alert('Lỗi thử giọng: ' + err);
        });
      }
    });
  }

  // Google AI Studio Open Button
  const openAiStudioBtn = document.getElementById('openAiStudioBtn');
  if (openAiStudioBtn) {
    openAiStudioBtn.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.open_google_ai_studio) {
        window.pywebview.api.open_google_ai_studio().catch(console.error);
      } else {
        window.open('https://aistudio.google.com/apikey', '_blank');
      }
    });
  }

  // Verify & Link Google Account Key Button
  const verifyGoogleBtn = document.getElementById('verifyGoogleBtn');
  if (verifyGoogleBtn) {
    verifyGoogleBtn.addEventListener('click', () => {
      const keyInput = document.getElementById('settingsApiKeyInput');
      const statusEl = document.getElementById('googleVerifyStatus');
      const rawKey = keyInput ? keyInput.value.trim() : '';

      verifyGoogleBtn.innerText = '⏳ Đang kiểm tra...';
      verifyGoogleBtn.disabled = true;

      if (window.pywebview && window.pywebview.api && window.pywebview.api.verify_google_account) {
        window.pywebview.api.verify_google_account(rawKey).then(res => {
          verifyGoogleBtn.innerText = '🔍 Kiểm tra & Liên kết';
          verifyGoogleBtn.disabled = false;
          if (res && res.success) {
            if (statusEl) {
              statusEl.innerText = res.message || '✅ Đã liên kết tài khoản Google AI thành công!';
              statusEl.className = 'text-[11px] font-bold text-emerald-500';
            }
            if (keyInput) keyInput.value = '';
            loadSettingsView();
          } else {
            if (statusEl) {
              statusEl.innerText = '❌ ' + ((res && res.error) || 'Không thể xác thực khóa.');
              statusEl.className = 'text-[11px] font-bold text-rose-500';
            }
          }
        }).catch(err => {
          verifyGoogleBtn.innerText = '🔍 Kiểm tra & Liên kết';
          verifyGoogleBtn.disabled = false;
          if (statusEl) statusEl.innerText = '❌ Lỗi: ' + err;
        });
      }
    });
  }

  // Smart Routing Mode Selector
  const settingsRoutingModeSelect = document.getElementById('settingsRoutingModeSelect');
  if (settingsRoutingModeSelect) {
    settingsRoutingModeSelect.addEventListener('change', (e) => {
      const mode = e.target.value;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_settings) {
        window.pywebview.api.save_settings({ routing_mode: mode }).then(() => {
          loadSettingsView();
          appendSingleMessage('Jarvis', `Đã chuyển chế độ điều phối AI sang: ${mode === 'auto' ? 'Smart Auto-Routing' : 'Cố định Model'}`);
        }).catch(console.error);
      }
    });
  }

  // Preferred Gemini Model Selector
  const settingsGeminiModelSelect = document.getElementById('settingsGeminiModelSelect');
  if (settingsGeminiModelSelect) {
    settingsGeminiModelSelect.addEventListener('change', (e) => {
      const modelId = e.target.value;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_settings) {
        window.pywebview.api.save_settings({ gemini_model: modelId }).then(() => {
          loadSettingsView();
          appendSingleMessage('Jarvis', `Đã cập nhật Model Gemini ưu tiên thành: ${modelId}`);
        }).catch(console.error);
      }
    });
  }

  // Initialization when pywebview is ready
  window.addEventListener('pywebviewready', () => {
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.get_system_stats().then(stats => {
        window.onStatsUpdate(stats);
      }).catch(console.error);

      window.pywebview.api.get_settings().then(settings => {
        if (settings) {
          updateTtsUI(settings.tts_enabled);
          if (settings.theme) {
            setTheme(settings.theme);
          }
        }
      }).catch(console.error);

      loadChatHistory();
      loadRemindersView();
      loadSettingsView();
    }
  });
});
