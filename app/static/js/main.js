/* =====================================================================
   HabitHero — main.js  |  Phase 6 Final
   ===================================================================== */

(function () {
  'use strict';

  /* ── Theme ─────────────────────────────────────────────────────── */
  const root = document.documentElement;

  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    localStorage.setItem('hh-theme', theme);
    const icon = document.getElementById('themeIcon');
    if (icon) icon.className = theme === 'dark' ? 'fa-solid fa-sun fs-5' : 'fa-solid fa-moon fs-5';
  }

  // Apply saved theme immediately (before DOMContentLoaded) to prevent flash
  applyTheme(localStorage.getItem('hh-theme') || 'light');

  /* ── DOMContentLoaded ──────────────────────────────────────────── */
  document.addEventListener('DOMContentLoaded', () => {

    /* Theme toggle button */
    document.getElementById('themeToggle')?.addEventListener('click', () => {
      applyTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
    });

    /* ── Sidebar scroll-position memory ────────────────────────── */
    // Restore saved scroll position BEFORE the user sees the sidebar jump
    const sidebar  = document.getElementById('sidebar');
    const appMain  = document.querySelector('.app-main');
    const toggler  = document.getElementById('sidebarToggle');

    if (sidebar) {
      // Restore scroll position immediately (synchronous, no flash)
      const savedScroll = sessionStorage.getItem('hh-sidebar-scroll');
      if (savedScroll !== null) {
        sidebar.scrollTop = parseInt(savedScroll, 10);
      }

      // If no saved position, scroll the active link into view (centred)
      if (savedScroll === null) {
        const activeLink = sidebar.querySelector('.sidebar-link.active');
        if (activeLink) {
          activeLink.scrollIntoView({ block: 'center', behavior: 'instant' });
        }
      }

      // Save scroll position on every sidebar link click, BEFORE navigation
      sidebar.querySelectorAll('a.sidebar-link').forEach(link => {
        link.addEventListener('click', () => {
          sessionStorage.setItem('hh-sidebar-scroll', sidebar.scrollTop);
        });
      });
    }

    // Create overlay for mobile
    let overlay = document.getElementById('sidebarOverlay');
    if (!overlay && sidebar) {
      overlay = document.createElement('div');
      overlay.id = 'sidebarOverlay';
      overlay.className = 'sidebar-overlay';
      document.body.appendChild(overlay);
      overlay.addEventListener('click', closeMobileSidebar);
    }

    function closeMobileSidebar() {
      sidebar?.classList.remove('mobile-open');
      overlay?.classList.remove('active');
    }

    if (toggler && sidebar) {
      toggler.addEventListener('click', () => {
        if (window.innerWidth < 992) {
          sidebar.classList.toggle('mobile-open');
          overlay?.classList.toggle('active');
        } else {
          sidebar.classList.toggle('collapsed');
          appMain?.classList.toggle('expanded');
          localStorage.setItem('hh-sidebar', sidebar.classList.contains('collapsed') ? 'collapsed' : 'open');
        }
      });
    }

    // Restore sidebar state on desktop
    if (window.innerWidth >= 992 && localStorage.getItem('hh-sidebar') === 'collapsed') {
      sidebar?.classList.add('collapsed');
      appMain?.classList.add('expanded');
    }

    // Close mobile sidebar on resize
    window.addEventListener('resize', () => {
      if (window.innerWidth >= 992) closeMobileSidebar();
    });

    /* ── Auto-dismiss alerts ────────────────────────────────────── */
    document.querySelectorAll('.alert.show').forEach(el => {
      setTimeout(() => {
        try { bootstrap.Alert.getOrCreateInstance(el).close(); } catch (_) {}
      }, 5000);
    });

    /* ── Scroll-reveal animations ───────────────────────────────── */
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('fade-in-up');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });

    document.querySelectorAll('[data-animate]').forEach(el => observer.observe(el));

    /* ── AJAX Habit Complete ────────────────────────────────────── */
    document.querySelectorAll('.complete-habit-btn').forEach(btn => {
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        const habitId    = this.dataset.habitId;
        const targetDate = this.dataset.date || '';
        const csrfToken  = document.querySelector('meta[name="csrf-token"]')?.content || '';

        // Optimistic UI — show spinner while waiting
        this.disabled = true;
        this.innerHTML = '<i class="fa-solid fa-spinner fa-spin me-1"></i>Saving…';

        // Send CSRF token BOTH as a form field AND as a header — covers all Flask-WTF modes
        const formData = new FormData();
        formData.append('csrf_token', csrfToken);
        if (targetDate) {
          formData.append('date', targetDate);
        }

        fetch(`/user/habits/${habitId}/complete`, {
          method:  'POST',
          headers: {
            'Accept':       'application/json',
            'X-CSRFToken':  csrfToken,       // header form for Flask-WTF
          },
          body: formData
        })
        .then(r => {
          if (!r.ok) {
            // Surface the HTTP error text so we can debug it
            return r.text().then(txt => {
              throw new Error(`HTTP ${r.status}: ${txt.slice(0, 120)}`);
            });
          }
          return r.json();
        })
        .then(data => {
          if (data.success) {
            // Update button state
            this.classList.remove('btn-outline-success', 'complete-habit-btn');
            this.disabled = true;
            const isCard = !!this.closest('.habit-card');

            if (data.has_more_time || data.display_status === 'In Progress') {
              this.classList.remove('btn-success');
              this.classList.add('btn-primary');
              this.innerHTML = '<i class="fa-solid fa-clock-rotate-left me-1"></i>In Progress';
            } else {
              this.classList.remove('btn-primary');
              this.classList.add('btn-success');
              this.innerHTML = '<i class="fa-solid fa-check me-1"></i>' + (isCard ? 'Done Today' : 'Done');
            }

            // Strike through title and update dot in habit row
            const row = document.getElementById(`habit-row-${habitId}`);
            if (row) {
              const title = row.querySelector('.fw-semibold, .fw-bold a, h6.fw-bold');
              if (title) title.classList.add('text-muted', 'text-decoration-line-through');
              const dot = row.querySelector('div[style*="border-radius:50%"]');
              if (dot) dot.style.background = '#10b981';

              // Remove any missed badge sibling
              const missedBadge = row.querySelector('.badge.rounded-pill .fa-times')?.closest('.badge');
              if (missedBadge) missedBadge.remove();

              // Update completions count
              const countEl = row.querySelector('.completions-count');
              if (countEl && data.completions !== undefined) {
                countEl.textContent = `${data.completions} completions`;
              }
            }

            // Update XP displays anywhere on the page
            document.querySelectorAll('.xp-display').forEach(el => {
              el.textContent = data.xp + ' XP';
            });

            showToast(data.message, 'success');
          } else {
            this.disabled = false;
            this.innerHTML = '<i class="fa-solid fa-check me-1"></i>Complete';
            showToast(data.message || 'Could not complete habit.', 'warning');
          }
        })
        .catch(err => {
          this.disabled = false;
          this.innerHTML = '<i class="fa-solid fa-check me-1"></i>Complete';
          console.error('Complete habit error:', err.message);
          showToast('Something went wrong. Please try again.', 'danger');
        });
      });
    });

    /* ── Chart.js global defaults ───────────────────────────────── */
    if (typeof Chart !== 'undefined') {
      const isDark = () => root.getAttribute('data-theme') === 'dark';

      function applyChartDefaults() {
        const dark = isDark();
        Chart.defaults.color = dark ? '#94a3b8' : '#64748b';
        Chart.defaults.borderColor = dark ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.06)';
        Chart.defaults.font.family = "'Inter', sans-serif";
        Chart.defaults.font.size   = 12;
        Chart.defaults.plugins.tooltip.backgroundColor = dark ? '#1e293b' : '#0f172a';
        Chart.defaults.plugins.tooltip.titleColor = '#f8fafc';
        Chart.defaults.plugins.tooltip.bodyColor  = '#94a3b8';
        Chart.defaults.plugins.tooltip.borderColor = dark ? '#334155' : 'rgba(255,255,255,0.1)';
        Chart.defaults.plugins.tooltip.borderWidth = 1;
        Chart.defaults.plugins.tooltip.padding = 10;
        Chart.defaults.plugins.tooltip.cornerRadius = 10;
        Chart.defaults.plugins.tooltip.displayColors = false;
      }

      applyChartDefaults();

      // Re-apply when theme changes
      const themeBtn = document.getElementById('themeToggle');
      if (themeBtn) {
        themeBtn.addEventListener('click', () => {
          setTimeout(applyChartDefaults, 50);
        });
      }
    }

    /* ── Number counter animation ───────────────────────────────── */
    document.querySelectorAll('[data-count]').forEach(el => {
      const target = parseInt(el.dataset.count, 10);
      const duration = 1200;
      const start = performance.now();

      function update(now) {
        const elapsed = now - start;
        const progress = Math.min(elapsed / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = Math.floor(eased * target).toLocaleString();
        if (progress < 1) requestAnimationFrame(update);
      }
      requestAnimationFrame(update);
    });

    /* ── Active nav link highlight (public navbar) ──────────────── */
    const currentPath = window.location.pathname;
    document.querySelectorAll('.glass-nav .nav-link').forEach(link => {
      const href = link.getAttribute('href');
      if (href && href !== '/' && currentPath.startsWith(href)) {
        link.classList.add('active');
      } else if (href === '/' && currentPath === '/') {
        link.classList.add('active');
      }
    });

    /* ── Confirm delete helper ──────────────────────────────────── */
    document.querySelectorAll('[data-confirm]').forEach(el => {
      el.addEventListener('click', e => {
        if (!confirm(el.dataset.confirm)) e.preventDefault();
      });
    });

  }); // end DOMContentLoaded

  /* ── Toast notification ───────────────────────────────────────── */
  window.showToast = function (message, type = 'info') {
    let container = document.getElementById('toastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toastContainer';
      // Must be position:fixed so toasts are always visible in the viewport
      container.style.cssText = [
        'position:fixed',
        'bottom:1.5rem',
        'right:1.5rem',
        'z-index:9999',
        'display:flex',
        'flex-direction:column',
        'align-items:flex-end',
        'gap:8px',
        'pointer-events:none',
      ].join(';');
      document.body.appendChild(container);
    }

    const icons = {
      success: 'fa-check-circle',
      danger:  'fa-exclamation-circle',
      warning: 'fa-triangle-exclamation',
      info:    'fa-info-circle'
    };

    const toastEl = document.createElement('div');
    toastEl.className = `toast align-items-center text-bg-${type} border-0 mb-0 show`;
    toastEl.style.pointerEvents = 'auto';
    toastEl.setAttribute('role', 'alert');
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body d-flex align-items-center gap-2">
          <i class="fa-solid ${icons[type] || icons.info}"></i>
          <span>${message}</span>
        </div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>`;

    container.appendChild(toastEl);

    const bsToast = new bootstrap.Toast(toastEl, { delay: 4500 });
    bsToast.show();
    toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
  };

})();
