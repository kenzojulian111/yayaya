   // ===== Helpers =====
   const $ = (sel) => document.querySelector(sel);
   const $$ = (sel) => Array.from(document.querySelectorAll(sel));
   const socket = typeof io !== 'undefined' ? io() : null;

   const log = (msg) => {
     const li = document.createElement('li');
     li.className = 'text-sm text-white/80 flex items-start gap-2';
     li.innerHTML = `<span class="mt-1 w-1.5 h-1.5 rounded-full bg-white/30"></span><span>${new Date().toLocaleTimeString()} — ${msg}</span>`;
     $('#logList').prepend(li);
   };
   const tgPush = (who, text) => {
     const wrap = document.createElement('div');
     wrap.className = 'flex ' + (who === 'me' ? 'justify-end' : 'justify-start');
     wrap.innerHTML = `
       <div class="max-w-[80%] px-3 py-2 rounded-xl border text-sm ${who==='me' ? 'bg-sakura-500/20 border-sakura-500/40' : 'bg-white/10 border-white/10'}">
         <div class="opacity-70 text-xs mb-0.5">${who === 'me' ? 'Saya' : 'Bot'}</div>
         <div>${text}</div>
       </div>`;
     const win = $('#tgWindow');
     win.appendChild(wrap); win.scrollTop = win.scrollHeight;
   };
   const sendCmd = async (command, timeoutMs = 8000) => {
     const ctrl = new AbortController();
     const t = setTimeout(() => ctrl.abort(), timeoutMs);
     try {
       const r = await fetch('/api/control', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ command }), signal: ctrl.signal });
       const j = await r.json().catch(() => ({}));
       log(`CMD: "${command}" → ${j.status || 'ok'}`);
       return j;
     } catch (e) { log('Gagal kirim perintah'); return null; }
     finally { clearTimeout(t); }
   };

   const animateNumber = (el, to, dur = 800) => {
     const from = parseFloat(el.textContent) || 0;
     const start = performance.now();
     const step = (now) => {
       const p = Math.min(1, (now - start) / dur);
       const val = from + (to - from) * p;
       el.textContent = Number.isInteger(to) ? Math.round(val) : val.toFixed(2);
       if (p < 1) requestAnimationFrame(step);
     };
     requestAnimationFrame(step);
   };

   // ===== Theme Toggle (single source of truth) =====
   $('#btnTheme').addEventListener('click', () => {
     document.documentElement.classList.toggle('dark');
     log('Theme toggled');
   });

   // ===== AC =====
   const acSlider = $('#acSlider');
   const acTemp = $('#acTemp');
   const acToggle = $('#acToggle');
   const acStateText = $('#acStateText');

   let acTimeout;
   acSlider.addEventListener('input', (e) => {
     acTemp.textContent = e.target.value;
     clearTimeout(acTimeout);
     acTimeout = setTimeout(() => sendCmd(`nyalakan ac ${acSlider.value}`), 500);
   });
   acToggle.addEventListener('click', async () => {
     const next = acStateText.textContent.trim() === 'OFF' ? 'nyalakan ac' : 'matikan ac';
     await sendCmd(next);
     acStateText.textContent = next === 'nyalakan ac' ? 'ON' : 'OFF';
   });

   // ===== Lamp =====
   const lampToggle = $('#lampToggle');
   const lampBulb = $('#lampBulb');
   const lampStateText = $('#lampStateText');
   lampToggle.addEventListener('click', async () => {
     const isOn = lampStateText.textContent.trim() === 'ON';
     const cmd = isOn ? 'matikan lampu kamar' : 'nyalakan lampu kamar';
     await sendCmd(cmd);
     lampStateText.textContent = isOn ? 'OFF' : 'ON';
     lampBulb.style.backgroundColor = isOn ? 'rgba(253,224,71,0.2)' : 'rgba(253,224,71,0.6)';
   });

   // ===== CCTV Realtime (MJPEG preferred) =====
   const cctvToggle = $('#cctvToggle');
   const cctvImg = $('#cctvStream');
   const cctvCanvas = $('#cctvCanvas');
   const cctvPlaceholder = $('#cctvPlaceholder');
   const cctvBadge = $('#cctvBadge');
   const btnShot = $('#btnShot');

   let cctvActive = false;
   let jpgTimer = null;

   const startCCTV = (mode = 'mjpeg') => {
     if (cctvActive) return;
     cctvActive = true;
     cctvBadge.classList.remove('hidden');
     cctvPlaceholder.classList.add('hidden');

     // Try MJPEG stream first
     if (mode === 'mjpeg') {
       cctvImg.src = '/cctv/stream.mjpg'; // <-- backend: serve multipart/x-mixed-replace
       cctvImg.classList.remove('hidden');
     } else {
       // JPG polling fallback (cache busting)
       const poll = () => {
         cctvImg.src = '/cctv/stream.jpg?t=' + Date.now();
       };
       cctvImg.classList.remove('hidden');
       poll();
       jpgTimer = setInterval(poll, 200); // ~5 fps
     }
   };

   const stopCCTV = () => {
     cctvActive = false;
     cctvBadge.classList.add('hidden');
     cctvImg.classList.add('hidden');
     cctvPlaceholder.classList.remove('hidden');
     cctvImg.src = '';
     if (jpgTimer) { clearInterval(jpgTimer); jpgTimer = null; }
     sendCmd('matikan cctv');
   };

   cctvToggle.addEventListener('click', () => {
     if (cctvActive) {
       stopCCTV();
     } else {
       // Try MJPEG. If it errors, fallback to JPG polling.
       sendCmd('aktifkan cctv');
       startCCTV('mjpeg');
       let failGuard = setTimeout(() => {
         if (!cctvImg.complete || cctvImg.naturalWidth === 0) {
           // fallback
           startCCTV('jpg');
         }
         clearTimeout(failGuard);
       }, 1500);
     }
   });

   btnShot.addEventListener('click', () => sendCmd('snapshot cctv'));

   // ===== Quick Actions =====
   $$('[data-cmd]').forEach(btn => btn.addEventListener('click', () => sendCmd(btn.dataset.cmd)));

   // ===== Telegram UI =====
   const tgForm = $('#tgForm');
   const tgInput = $('#tgInput');
   tgForm.addEventListener('submit', (e) => {
     e.preventDefault();
     const txt = tgInput.value.trim();
     if (!txt) return;
     tgPush('me', txt);
     fetch('/telegram/relay', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: txt }) });
     tgInput.value = '';
   });

   // ===== Chart: Daily Usage for Current Month =====
   const chartCtx = document.getElementById('powerChart').getContext('2d');
   const gradient = chartCtx.createLinearGradient(0, 0, 0, 240);
   gradient.addColorStop(0, 'rgba(239, 68, 68, 0.5)');
   gradient.addColorStop(1, 'rgba(239, 68, 68, 0)');

   const now = new Date();
   const year = now.getFullYear();
   const month = now.getMonth();
   const daysInMonth = new Date(year, month + 1, 0).getDate();
   const dayLabels = Array.from({ length: daysInMonth }, (_, i) => `${i + 1}`);

   const powerChart = new Chart(chartCtx, {
     type: 'line',
     data: {
       labels: dayLabels,
       datasets: [{
         label: 'kWh',
         data: Array(daysInMonth).fill(0),
         fill: true,
         backgroundColor: gradient,
         borderColor: '#ef4444',
         pointRadius: 2,
         tension: 0.25,
       }]
     },
     options: {
       responsive: true,
       animation: { duration: 700 },
       scales: {
         y: { beginAtZero: true, title: { display: true, text: 'kWh' } },
         x: { title: { display: true, text: 'Hari' } }
       },
       plugins: {
         tooltip: { mode: 'index', intersect: false },
         legend: { display: false }
       }
     }
   });

   const setMonthlySeries = (series = []) => {
     const s = series.slice(0, daysInMonth);
     // Smooth animate by interpolating on the fly
     powerChart.data.datasets[0].data = s;
     powerChart.update();
   };

   // ===== Socket realtime (optional) =====
   if (socket) {
     socket.on('connect', () => log('Socket connected'));
     socket.on('disconnect', () => log('Socket disconnected'));

     socket.on('status', (d) => log(`Socket status: ${d.message}`));
     socket.on('telegram_message', (d) => tgPush(d.who || 'bot', d.text || ''));

     // Realtime daily series update: expect { series: [kWh per day], kwhToday, rupiahToday }
     socket.on('power_daily', (d) => {
       if (!d) return;
       if (Array.isArray(d.series)) setMonthlySeries(d.series);
       if (typeof d.kwhToday === 'number') animateNumber($('#kwhToday'), d.kwhToday);
       if (typeof d.rupiahToday === 'number') $('#rupiahToday').textContent = d.rupiahToday.toLocaleString('id-ID');
       $('#lastUpdate').textContent = new Date().toLocaleString();
     });

     // Keep old event for compatibility
     socket.on('power_update', (d) => {
       if (!d) return;
       if (d.series) setMonthlySeries(d.series);
       if (d.kwhToday !== undefined) animateNumber($('#kwhToday'), d.kwhToday);
       if (d.rupiahToday !== undefined) $('#rupiahToday').textContent = d.rupiahToday.toLocaleString('id-ID');
       $('#lastUpdate').textContent = new Date().toLocaleString();
     });
   }

   // ===== Initial refresh & polling fallback =====
   const refresh = async () => {
     try {
       const r = await fetch('/api/status');
       const s = await r.json();
       if (s.ac) { $('#acStateText').textContent = s.ac.on ? 'ON' : 'OFF'; $('#acTemp').textContent = s.ac.temp ?? 24; $('#acSlider').value = s.ac.temp ?? 24; }
       if (s.lampu) { $('#lampStateText').textContent = s.lampu.on ? 'ON' : 'OFF'; $('#lampBulb').style.backgroundColor = s.lampu.on ? 'rgba(253,224,71,0.6)' : 'rgba(253,224,71,0.2)'; }
       if (s.tarif) $('#tarifInfo').textContent = `Rp ${s.tarif.toLocaleString('id-ID')}/kWh`;
       if (typeof s.kwhToday === 'number') animateNumber($('#kwhToday'), s.kwhToday);
       if (typeof s.rupiahToday === 'number') $('#rupiahToday').textContent = s.rupiahToday.toLocaleString('id-ID');
       if (Array.isArray(s.logs)) { s.logs.slice(-20).forEach(item => log(item)); }
     } catch {}

     try {
       const r2 = await fetch('/api/power/daily'); // expect: { series: [kWh per day] }
       const j2 = await r2.json();
       if (Array.isArray(j2.series)) setMonthlySeries(j2.series);
       $('#lastUpdate').textContent = new Date().toLocaleString();
     } catch {}
   };
   refresh();

   // Poll as fallback if no socket
   if (!socket) setInterval(refresh, 10000);

   // ===== Clear Logs =====
   $('#btnClearLog').addEventListener('click', () => $('#logList').innerHTML = '');

   const chatToggle = document.getElementById("chat-toggle");
const chatBox = document.getElementById("chat-box");
const chatClose = document.getElementById("chat-close");
const chatSend = document.getElementById("chat-send");
const chatText = document.getElementById("chat-text");
const chatMessages = document.getElementById("chat-messages");

// Toggle open
chatToggle.addEventListener("click", () => {
  chatBox.classList.toggle("hidden");
});

// Close button
chatClose.addEventListener("click", () => {
  chatBox.classList.add("hidden");
});

// Send message to backend
chatSend.addEventListener("click", async () => {
  const msg = chatText.value.trim();
  if (!msg) return;

  // tampilkan pesan user
  const userMsg = document.createElement("div");
  userMsg.className = "user-msg";
  userMsg.textContent = msg;
  chatMessages.appendChild(userMsg);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  chatText.value = "";

  // bikin indikator typing Elara
  const typing = document.createElement("div");
  typing.classList.add("typing");
  typing.innerHTML = `Elara is typing <span></span><span></span><span></span>`;
  chatMessages.appendChild(typing);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  try {
    // panggil backend route "/chat"
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: msg })
    });
    const data = await res.json();

    // hapus indikator typing
    typing.remove();

    // tampilkan balasan bot
    const botMsg = document.createElement("div");
    botMsg.className = "bot-msg";
    botMsg.textContent = data.reply || "(no reply)";
    chatMessages.appendChild(botMsg);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  } catch (err) {
    console.error("Error:", err);
    typing.remove();
  }
});
tailwind.config = {
    darkMode: 'class',
    theme: {
      extend: {
        fontFamily: {
          jp: ["'Noto Sans JP'", 'ui-sans-serif', 'system-ui']
        },
        colors: {
          gold: {400:'#FFD700',500:'#E6C200',600:'#C9A400'},
          jred: {400:'#ef4444',500:'#dc2626',600:'#b91c1c'},
          ink: {900:'#0a0a0a',800:'#121212',700:'#1f1f1f'},
          sakura: {400:'#fb7185',500:'#f43f5e'},
          matcha: {400:'#34d399',500:'#10b981'}
        },
        boxShadow: { bento: '0 10px 30px -10px rgba(0,0,0,0.35)' },
        keyframes: {
          floaty: { '0%,100%': { transform: 'translateY(0)' }, '50%': { transform: 'translateY(-4px)' } },
          fadeInUp: { '0%': { opacity: 0, transform: 'translateY(8px)' }, '100%': { opacity: 1, transform: 'translateY(0)' } },
        },
        animation: {
          floaty: 'floaty 3s ease-in-out infinite',
          fadeInUp: 'fadeInUp .5s ease both'
        }
      }
    }
  }