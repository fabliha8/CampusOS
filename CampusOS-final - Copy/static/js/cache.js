(() => {
    'use strict';

    const $ = (id) => document.getElementById(id);
    const presets = {
        locality: {
            capacity: 3,
            requests: [1, 2, 3, 1, 2, 3, 1, 2, 3],
            note: 'A small working set is reused repeatedly. Because all three blocks fit in the cache, the first pass misses and later passes should mostly hit.'
        },
        sequential: {
            capacity: 3,
            requests: [1, 2, 3, 4, 5, 6, 7, 8, 9],
            note: 'A sequential scan reads each block once and does not reuse it. The cache fills and replaces old blocks, but there are no later reuses to benefit from.'
        },
        thrashing: {
            capacity: 3,
            requests: [1, 2, 3, 4, 1, 2, 3, 4, 1, 2, 3, 4],
            note: 'The working set contains four blocks but the cache holds only three. The repeated cycle continually pushes out the next needed block: this is cache thrashing.'
        },
        mixed: {
            capacity: 4,
            requests: [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2],
            note: 'A mixed pattern combines new blocks and repeated hot blocks. Watch how frequently used blocks survive while older, less recently used blocks are replaced.'
        }
    };

    let events = [];
    let summary = null;
    let currentIndex = -1;
    let playbackTimer = null;
    let runId = null;

    function escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, (char) => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        })[char]);
    }

    function parseRequests() {
        const raw = $('cacheRequests').value.trim();
        if (!raw) throw new Error('Enter at least one disk block request.');
        const tokens = raw.split(/[\s,;]+/).filter(Boolean);
        if (tokens.length > 200) throw new Error('Use no more than 200 requests in one simulation.');
        const values = tokens.map((token) => {
            if (!/^\d+$/.test(token)) throw new Error(`“${token}” is not a valid block number. Use non-negative integers.`);
            const value = Number(token);
            if (!Number.isSafeInteger(value)) throw new Error('A block number is too large.');
            return value;
        });
        return values;
    }

    function setMessage(message, type = '') {
        const el = $('cacheMessage');
        el.textContent = message;
        el.className = `cache-message ${type}`;
    }

    function stopPlayback() {
        if (playbackTimer !== null) {
            window.clearInterval(playbackTimer);
            playbackTimer = null;
        }
        const play = $('playCacheSteps');
        if (play) play.textContent = '▶ Auto play';
    }

    function loadScenario(name) {
        const preset = presets[name];
        if (!preset) return;
        stopPlayback();
        $('cacheCapacity').value = preset.capacity;
        $('cacheRequests').value = preset.requests.join(', ');
        $('scenarioNote').textContent = preset.note;
        setMessage(`Loaded scenario: ${name.replace('-', ' ')}. Press Run simulation to inspect it.`, 'info');
    }

    function resetView() {
        stopPlayback();
        events = [];
        summary = null;
        currentIndex = -1;
        runId = null;
        $('kpiHitRate').textContent = '—';
        $('kpiHits').textContent = '0';
        $('kpiDiskReads').textContent = '0';
        $('kpiEvictions').textContent = '0';
        $('cacheFrames').innerHTML = '<div class="cache-empty-state">Run a scenario to populate the cache frames.</div>';
        $('lruPointer').textContent = '—';
        $('mruPointer').textContent = '—';
        $('cacheCurrentEvent').innerHTML = '<div class="event-placeholder-icon">↳</div><div><strong>Waiting for first access</strong><p>Run the simulation. Each request will update this memory view.</p></div>';
        $('cacheStepCounter').textContent = 'No simulation loaded';
        $('cacheProgressPercent').textContent = '0%';
        $('cacheProgressBar').style.width = '0%';
        $('cacheTimeline').innerHTML = '<p>Run a simulation to create the access timeline.</p>';
        $('cacheResultBadge').textContent = 'WAITING';
        $('cacheResultBadge').className = 'cache-result-badge neutral';
        $('cacheRequestedBlock').textContent = 'No block selected';
        $('cacheDecisionTitle').textContent = 'The cache is ready to learn';
        $('cacheDecisionText').textContent = 'The simulator will explain whether a request is a hit or a miss, whether a disk read occurs, and why a block is moved or evicted.';
        $('cacheMissType').textContent = '—';
        $('cacheMissText').textContent = 'A miss classification appears when a requested block is not in the cache.';
        $('cachePerformanceBars').innerHTML = '<p>Performance will appear after the simulation.</p>';
        $('cacheTraceCount').textContent = '0 accesses';
        $('cacheTraceBody').innerHTML = '<tr><td colspan="6" class="cache-table-empty">No trace yet. Run a scenario above.</td></tr>';
        $('prevCacheStep').disabled = true;
        $('nextCacheStep').disabled = true;
        $('playCacheSteps').disabled = true;
        setMessage('Simulation cleared. Your saved run history is unchanged.', 'info');
    }

    function renderKpis(state) {
        $('kpiHitRate').textContent = `${state.hit_percent}%`;
        $('kpiHits').textContent = state.hits;
        $('kpiDiskReads').textContent = state.disk_reads;
        $('kpiEvictions').textContent = state.evictions;
    }

    function renderFrames(event) {
        const capacity = summary.capacity;
        const entries = event.entries;
        const frames = [];
        for (let i = 0; i < capacity; i += 1) {
            if (i < entries.length) {
                const block = entries[i];
                const position = entries.length === 1 ? 'LRU / MRU' : (i === 0 ? 'LRU' : (i === entries.length - 1 ? 'MRU' : `RECENCY ${i + 1}`));
                const isCurrent = block === event.block;
                const isLru = i === 0;
                const isMru = i === entries.length - 1;
                frames.push(`<div class="cache-frame ${isCurrent ? 'is-current' : ''} ${isLru ? 'is-lru' : ''} ${isMru ? 'is-mru' : ''}">
                    <div class="cache-frame-top"><span>LRU POSITION ${i + 1}</span><span>${position}</span></div>
                    <strong>${escapeHtml(block)}</strong>
                    <small>${isCurrent ? (event.hit ? 'RECENTLY ACCESSED' : 'JUST LOADED') : 'IN CACHE'}</small>
                </div>`);
            } else {
                frames.push(`<div class="cache-frame is-empty"><div class="cache-frame-top"><span>LRU POSITION ${i + 1}</span><span>EMPTY</span></div><strong>—</strong><small>AVAILABLE SPACE</small></div>`);
            }
        }
        $('cacheFrames').innerHTML = frames.join('');
        $('lruPointer').textContent = event.lru_block === null ? '—' : `Block ${event.lru_block}`;
        $('mruPointer').textContent = event.mru_block === null ? '—' : `Block ${event.mru_block}`;

        const eventClass = event.hit ? 'hit' : 'miss';
        const title = event.hit ? `Block ${event.block} was found in memory` : (event.evicted !== null ? `Block ${event.evicted} was replaced` : `Block ${event.block} was loaded into cache`);
        const sub = event.hit
            ? `No disk read · Block ${event.block} moved to MRU`
            : (event.evicted !== null ? `Disk read required · LRU block ${event.evicted} evicted` : 'Disk read required · A free frame was available');
        $('cacheCurrentEvent').innerHTML = `<div class="cache-event-icon ${eventClass}">${event.hit ? '✓' : '↓'}</div><div><strong>${escapeHtml(title)}</strong><p>${escapeHtml(sub)}</p></div><span class="cache-event-step">STEP ${event.step}</span>`;
    }

    function renderTimeline() {
        $('cacheTimeline').innerHTML = events.map((event, index) => {
            const resultClass = event.hit ? 'timeline-hit' : 'timeline-miss';
            const active = index === currentIndex ? 'active' : '';
            return `<button class="cache-timeline-item ${resultClass} ${active}" data-step="${index}" title="Jump to step ${event.step}: block ${event.block}"><small>${event.step}</small><strong>${event.block}</strong><span>${event.hit ? 'HIT' : 'MISS'}</span></button>`;
        }).join('');
    }

    function renderTrace() {
        $('cacheTraceCount').textContent = `${events.length} accesses`;
        $('cacheTraceBody').innerHTML = events.map((event, index) => {
            const active = index === currentIndex ? 'selected' : '';
            const result = event.hit ? '<span class="trace-pill hit">HIT</span>' : '<span class="trace-pill miss">MISS</span>';
            const missType = event.miss_type ? escapeHtml(event.miss_type.toUpperCase()) : '—';
            const evicted = event.evicted === null ? '—' : `<span class="trace-evicted">${escapeHtml(event.evicted)}</span>`;
            const order = event.entries.length ? event.entries.map(escapeHtml).join(' → ') : '—';
            return `<tr class="${active}" data-step="${index}" tabindex="0" role="button" aria-label="Show simulation step ${event.step}"><td>${event.step}</td><td><strong>${event.block}</strong></td><td>${result}</td><td>${missType}</td><td>${evicted}</td><td class="trace-order">${order}</td></tr>`;
        }).join('');
    }

    function renderPerformance() {
        const hit = summary.hit_percent;
        const miss = summary.miss_percent;
        const total = summary.total_requests || 1;
        const compulsory = summary.compulsory_misses;
        const capacityMiss = summary.capacity_misses;
        const bars = [
            { label: 'Cache hits', value: summary.hits, pct: hit, type: 'hit' },
            { label: 'Cache misses', value: summary.misses, pct: miss, type: 'miss' },
            { label: 'Compulsory misses', value: compulsory, pct: compulsory / total * 100, type: 'compulsory' },
            { label: 'Capacity misses', value: capacityMiss, pct: capacityMiss / total * 100, type: 'capacity' }
        ];
        $('cachePerformanceBars').innerHTML = `${bars.map((bar) => `<div class="cache-performance-row"><div><span>${bar.label}</span><strong>${bar.value} <small>(${bar.pct.toFixed(1)}%)</small></strong></div><div class="cache-performance-track"><i class="${bar.type}" style="width:${Math.max(0, Math.min(100, bar.pct))}%"></i></div></div>`).join('')}
            <div class="cache-saved-read-callout"><span class="saved-read-icon">↘</span><div><strong>${summary.disk_reads_saved} disk read${summary.disk_reads_saved === 1 ? '' : 's'} avoided</strong><p>Every cache hit served the request from memory instead of reading that block from disk.</p></div></div>
            <div class="cache-small-metrics"><div><span>Unique blocks</span><strong>${summary.unique_blocks}</strong></div><div><span>Frames occupied</span><strong>${summary.utilized_frames} / ${summary.capacity}</strong></div><div><span>Frames unused</span><strong>${summary.unused_frames}</strong></div></div>`;
    }

    function renderStep(index) {
        if (!events.length) return;
        currentIndex = Math.max(0, Math.min(index, events.length - 1));
        const event = events[currentIndex];
        renderKpis(event);
        renderFrames(event);
        renderTimeline();
        renderTrace();

        const progress = ((currentIndex + 1) / events.length) * 100;
        $('cacheStepCounter').textContent = `Step ${currentIndex + 1} of ${events.length}`;
        $('cacheProgressPercent').textContent = `${Math.round(progress)}%`;
        $('cacheProgressBar').style.width = `${progress}%`;
        $('cacheResultBadge').textContent = event.status;
        $('cacheResultBadge').className = `cache-result-badge ${event.hit ? 'hit' : 'miss'}`;
        $('cacheRequestedBlock').textContent = `Requested block ${event.block}`;
        $('cacheDecisionTitle').textContent = event.decision;
        $('cacheDecisionText').textContent = event.explanation;
        if (event.hit) {
            $('cacheMissType').textContent = 'Not a miss';
            $('cacheMissText').textContent = `The requested block ${event.block} was already resident in cache. No disk read was needed.`;
        } else if (event.miss_type === 'compulsory') {
            $('cacheMissType').textContent = 'Compulsory miss';
            $('cacheMissText').textContent = 'This is the first time this block has appeared in the request sequence. The cache could not contain it earlier.';
        } else {
            $('cacheMissType').textContent = 'Capacity miss';
            $('cacheMissText').textContent = 'This block was requested before, but it had been removed because the cache could not hold the active working set.';
        }
        $('prevCacheStep').disabled = currentIndex === 0;
        $('nextCacheStep').disabled = currentIndex === events.length - 1;
    }

    async function runSimulation() {
        stopPlayback();
        let requests;
        const capacity = Number($('cacheCapacity').value);
        try {
            requests = parseRequests();
            if (!Number.isInteger(capacity) || capacity < 1 || capacity > 32) {
                throw new Error('Cache capacity must be a whole number from 1 to 32 frames.');
            }
        } catch (error) {
            setMessage(error.message, 'error');
            return;
        }

        $('runCacheBtn').disabled = true;
        $('runCacheBtn').textContent = 'Running…';
        setMessage('Processing each memory access and recording the LRU decision…', 'info');
        try {
            const response = await fetch('/api/cache/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ capacity, requests })
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || 'The simulation could not be completed.');
            events = data.result.events;
            summary = data.result.summary;
            runId = data.result.run_id;
            if (!events.length) throw new Error('The request sequence is empty. Add at least one block request.');
            renderPerformance();
            renderStep(0);
            $('playCacheSteps').disabled = false;
            $('prevCacheStep').disabled = true;
            $('nextCacheStep').disabled = events.length <= 1;
            setMessage(`Simulation #${runId} completed. Use Previous / Next or Auto play to inspect each access.`, 'success');
            await loadHistory();
        } catch (error) {
            setMessage(error.message, 'error');
        } finally {
            $('runCacheBtn').disabled = false;
            $('runCacheBtn').textContent = '▶ Run simulation';
        }
    }

    function stepBy(delta) {
        if (!events.length) return;
        stopPlayback();
        renderStep(currentIndex + delta);
    }

    function togglePlayback() {
        if (!events.length) return;
        if (playbackTimer !== null) {
            stopPlayback();
            return;
        }
        if (currentIndex >= events.length - 1) renderStep(0);
        $('playCacheSteps').textContent = 'Ⅱ Pause';
        playbackTimer = window.setInterval(() => {
            if (currentIndex >= events.length - 1) {
                stopPlayback();
                return;
            }
            renderStep(currentIndex + 1);
        }, 1100);
    }

    async function loadHistory() {
        try {
            const response = await fetch('/api/cache/history');
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || 'Unable to load history.');
            if (!data.history.length) {
                $('cacheHistory').innerHTML = '<p>No saved cache runs yet. Run a simulation to create the first entry.</p>';
                return;
            }
            $('cacheHistory').innerHTML = data.history.map((item) => {
                const hit = Number(item.summary.hit_percent || 0);
                const totalRequests = Number(item.summary.total_requests ?? (item.request_queue || []).length);
                const sequence = (item.request_queue || []).slice(0, 12).join(', ');
                const suffix = (item.request_queue || []).length > 12 ? '…' : '';
                return `<article class="cache-history-item"><div class="history-run-id">#${item.run_id}</div><div class="history-run-main"><strong>${totalRequests} accesses · ${item.capacity} frames</strong><p>${escapeHtml(sequence + suffix)}</p><small>${escapeHtml(item.created_at || '')}</small></div><div class="history-run-rate"><strong>${hit}%</strong><span>hit rate</span></div></article>`;
            }).join('');
        } catch (error) {
            $('cacheHistory').innerHTML = `<p class="cache-error-text">${escapeHtml(error.message)}</p>`;
        }
    }

    function handleJump(target) {
        const button = target.closest('[data-step]');
        if (!button) return;
        const index = Number(button.dataset.step);
        if (Number.isInteger(index)) {
            stopPlayback();
            renderStep(index);
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        $('cacheScenario').addEventListener('change', (event) => {
            if (event.target.value === 'custom') {
                $('scenarioNote').textContent = 'Enter your own block sequence. Use repeated values to observe hits and more unique blocks than frames to observe replacement.';
                return;
            }
            loadScenario(event.target.value);
        });
        $('runCacheBtn').addEventListener('click', runSimulation);
        $('resetCacheBtn').addEventListener('click', resetView);
        $('prevCacheStep').addEventListener('click', () => stepBy(-1));
        $('nextCacheStep').addEventListener('click', () => stepBy(1));
        $('playCacheSteps').addEventListener('click', togglePlayback);
        $('cacheTimeline').addEventListener('click', (event) => handleJump(event.target));
        $('cacheTraceBody').addEventListener('click', (event) => handleJump(event.target));
        $('cacheTraceBody').addEventListener('keydown', (event) => {
            if ((event.key === 'Enter' || event.key === ' ') && event.target.matches('tr[data-step]')) {
                event.preventDefault();
                handleJump(event.target);
            }
        });
        $('refreshCacheHistory').addEventListener('click', loadHistory);
        loadScenario('locality');
        loadHistory();
    });
})();
