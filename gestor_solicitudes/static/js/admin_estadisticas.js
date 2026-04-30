document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.meter-fill').forEach((element) => {
        const width = Math.max(0, Math.min(100, parseFloat(element.dataset.width || '0')));
        element.style.width = `${width}%`;
    });
});

