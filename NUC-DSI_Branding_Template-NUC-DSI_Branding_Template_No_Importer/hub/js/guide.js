(function () {
    var tooltip = null;
    var active = false;

    function createTooltip() {
        var el = document.createElement('div');
        el.id = 'guide-tooltip';
        el.style.cssText = [
            'position:fixed',
            'z-index:99999',
            'max-width:340px',
            'background:#1a1a2e',
            'color:#e0e0f0',
            'border-left:4px solid #7c3aed',
            'border-radius:6px',
            'padding:12px 16px',
            'font-size:13px',
            'line-height:1.5',
            'box-shadow:0 4px 24px rgba(0,0,0,0.45)',
            'pointer-events:none',
            'display:none',
        ].join(';');
        document.body.appendChild(el);
        return el;
    }

    function parseGuide(raw) {
        // Format: "Label | file: path/to/file | change: what to do"
        var parts = raw.split('|').map(function (s) { return s.trim(); });
        var label = parts[0] || '';
        var file = '';
        var change = '';
        parts.slice(1).forEach(function (p) {
            if (p.toLowerCase().startsWith('file:')) file = p.slice(5).trim();
            else if (p.toLowerCase().startsWith('change:')) change = p.slice(7).trim();
        });
        return { label: label, file: file, change: change };
    }

    function showTooltip(e) {
        if (!active) return;
        var target = e.currentTarget;
        var raw = target.getAttribute('data-guide');
        if (!raw) return;
        var info = parseGuide(raw);

        var html = '<strong style="font-size:14px;color:#c4b5fd">' + escHtml(info.label) + '</strong>';
        if (info.file) html += '<div style="margin-top:6px"><span style="color:#9ca3af">File: </span><code style="color:#86efac;font-size:12px">' + escHtml(info.file) + '</code></div>';
        if (info.change) html += '<div style="margin-top:4px"><span style="color:#9ca3af">Change: </span>' + escHtml(info.change) + '</div>';

        tooltip.innerHTML = html;
        tooltip.style.display = 'block';
        positionTooltip(e);
    }

    function moveTooltip(e) {
        if (!active) return;
        positionTooltip(e);
    }

    function hideTooltip() {
        if (tooltip) tooltip.style.display = 'none';
    }

    function positionTooltip(e) {
        var x = e.clientX + 16;
        var y = e.clientY + 16;
        var tw = tooltip.offsetWidth;
        var th = tooltip.offsetHeight;
        if (x + tw > window.innerWidth - 8) x = e.clientX - tw - 16;
        if (y + th > window.innerHeight - 8) y = e.clientY - th - 16;
        tooltip.style.left = x + 'px';
        tooltip.style.top = y + 'px';
    }

    function escHtml(s) {
        return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }

    function attachHandlers() {
        document.querySelectorAll('[data-guide]').forEach(function (el) {
            el.addEventListener('mouseenter', showTooltip);
            el.addEventListener('mousemove', moveTooltip);
            el.addEventListener('mouseleave', hideTooltip);
        });
    }

    function toggleGuide() {
        active = !active;
        document.body.classList.toggle('guide-active', active);
        var btn = document.getElementById('guide-toggle-btn');
        if (btn) {
            btn.textContent = active ? 'Exit Guide Mode' : 'Customization Guide';
            btn.classList.toggle('guide-btn-active', active);
        }
        if (!active) hideTooltip();
    }

    document.addEventListener('DOMContentLoaded', function () {
        tooltip = createTooltip();
        attachHandlers();

        var btn = document.getElementById('guide-toggle-btn');
        if (btn) btn.addEventListener('click', toggleGuide);
    });

    window.DSIGuide = { toggle: toggleGuide };
})();
