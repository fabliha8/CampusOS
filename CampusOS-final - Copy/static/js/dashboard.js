(() => {
    'use strict';
    const root = document.getElementById('dashboardPage');
    if (!root) return;

    const set = (key, value) => {
        root.querySelectorAll(`[data-stat="${key}"]`).forEach((node) => {
            node.textContent = value ?? 0;
        });
    };

    const renderRuns = (runs) => {
        const target = document.getElementById('dashboardRecentRuns');
        if (!target) return;
        if (!runs || !runs.length) {
            target.innerHTML = '<div class="dashboard-empty"><span>◷</span><strong>No simulations yet</strong><p>Your recent disk scheduling runs will appear here.</p></div>';
            return;
        }
        target.innerHTML = runs.map((run) => `
            <div class="recent-run">
                <span class="run-mark">↗</span>
                <div><strong>${String(run.algorithm || 'Algorithm').toUpperCase()}</strong><small>${String(run.created_at || '')}</small></div>
                <b>${run.total_head_movement ?? '—'} <small>tracks</small></b>
            </div>`).join('');
    };

    async function refreshDashboard() {
        const button = document.getElementById('refreshDashboard');
        if (button) button.classList.add('is-refreshing');
        try {
            const response = await fetch('/api/dashboard/summary', { cache: 'no-store' });
            const payload = await response.json();
            if (!response.ok || !payload.success) throw new Error(payload.message || 'Could not refresh dashboard.');
            const s = payload.stats;
            Object.entries(s).forEach(([key, value]) => {
                if (typeof value !== 'object' || value === null) set(key, value);
            });
            const bar = document.getElementById('diskUtilizationBar');
            if (bar) bar.style.width = `${Math.max(0, Math.min(100, Number(s.utilization_percent || 0)))}%`;
            renderRuns(s.recent_simulations);
            const stamp = document.getElementById('dashboardUpdated');
            if (stamp) stamp.textContent = `Updated ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
        } catch (error) {
            const stamp = document.getElementById('dashboardUpdated');
            if (stamp) stamp.textContent = 'Could not refresh · showing last saved values';
        } finally {
            if (button) button.classList.remove('is-refreshing');
        }
    }

    document.getElementById('refreshDashboard')?.addEventListener('click', refreshDashboard);
    refreshDashboard();
    window.setInterval(refreshDashboard, 20000);
})();
