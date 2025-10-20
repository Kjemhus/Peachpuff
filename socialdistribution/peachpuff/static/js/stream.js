window.addEventListener('load', main);

async function loadComments(entryFqid, csrfToken) {
    const url = `entry/${entryFqid}/comments`

    return await fetch(url, {
        method: 'GET',
        headers: {
            'X-CSRFToken': csrfToken
        },
    }).then(response => response.text());
}

function main() {
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    document.querySelectorAll('.entry-like-btn').forEach(likeBtn => {
        const liked = likeBtn.dataset.liked === "True";
        if (liked) {
            likeBtn.classList.add('liked');
        }
        likeBtn.addEventListener('click', async () => {
            const entryFqid = encodeURIComponent(likeBtn.dataset.fqid);

            const url = `/entry/${entryFqid}/like`
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': csrfToken
                },
                body: new URLSearchParams({ 'like': !likeBtn.classList.contains('liked') }).toString()
            });

            if (response.ok) {
                const json = await response.json();

                if (likeBtn.classList.contains('liked')) {
                    likeBtn.classList.remove('liked');
                }
                else {
                    likeBtn.classList.add('liked');
                }

                const likesEl = likeBtn.closest('.post-card').querySelector('.likes');
                if (likesEl) {
                    likesEl.textContent = `👍 ${json['like_count']}`;
                }
            }
        });
    });

    document.querySelectorAll('.comment-btn').forEach(commentBtn => {
        const entryFqid = encodeURIComponent(commentBtn.dataset.fqid);
        const entryEl = commentBtn.closest('.post-card');
        commentBtn.addEventListener('click', async () => {
            const placeholder = entryEl.querySelector('.comment-placeholder')
            if (placeholder) {
                placeholder.outerHTML = await loadComments(entryFqid, csrfToken);
                const commentList = entryEl.querySelector('.comment-list');
                const commentInput = commentList.querySelector('.comment-input');
                const commentPostBtn = commentList.querySelector('.comment-submit-btn');
                commentPostBtn.addEventListener('click', async () => {
                    const url = `/entry/${entryFqid}/comment`
                    const response = await fetch(url, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/x-www-form-urlencoded',
                            'X-CSRFToken': csrfToken
                        },
                        body: new URLSearchParams({ 'content_type': 'text/plain', 'content': commentInput.value.trim()}).toString()
                    });
                    commentInput.value = '';
                    if (response.ok) {
                        const newComments = await response.text();
                        commentList.outerHTML = newComments;
                    }
                });
            }
            else {
                const commentList = entryEl.querySelector('.comment-list');
                const placeholder = document.createElement('div');
                placeholder.className = 'comment-placeholder';
                commentList.replaceWith(placeholder);
            }
        });
    });
}