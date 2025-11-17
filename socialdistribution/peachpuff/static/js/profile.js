window.addEventListener('load', main);

function main() {
    const copyIdBtn = document.getElementById('copy-id-btn');
    copyIdBtn.addEventListener('click', () => {
        const fqid = copyIdBtn.dataset.fqid;

        if (!fqid) return;

        navigator.clipboard.writeText(fqid).then(() => {
            const existing = document.querySelector(".copy-msg");
            if (existing) existing.remove();

            // Create toast box
            const toast = document.createElement("div");
            toast.className = "copy-msg";
            toast.textContent = "Copied!";

            document.body.appendChild(toast);

            setTimeout(() => {
                toast.remove();
            }, 2000);
        });
    });
}