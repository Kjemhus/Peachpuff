window.addEventListener('load', main);

function main() {
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    document.querySelectorAll('.like-btn').forEach(likeBtn => {
        const liked = likeBtn.dataset.liked === "True";
        if (liked) {
            likeBtn.classList.add('like-btn-liked');
        }
        likeBtn.addEventListener('click', async (e) => {
            const entryFqid = encodeURIComponent(likeBtn.dataset.fqid);

            const url = `/entry/${entryFqid}/like`
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': csrfToken
                },
                body: new URLSearchParams({ 'like': !likeBtn.classList.contains('like-btn-liked') }).toString()
            });

            if (response.ok) {
                const json = await response.json();
                
                if (likeBtn.classList.contains('like-btn-liked')) {
                    likeBtn.classList.remove('like-btn-liked');
                }
                else {
                    likeBtn.classList.add('like-btn-liked');
                }

                const likesEl = likeBtn.parentElement.parentElement.querySelector('.likes');
                if (likesEl) {
                    likesEl.textContent = `👍 ${json['like_count']}`;
                }
            }
        });
    })
}