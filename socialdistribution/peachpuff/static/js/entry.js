window.addEventListener('load', main);

function initLikeButtons(selector, csrfToken, type, likesElementGetter, likesElementFormatter) {
    document.querySelectorAll(selector).forEach(btn => {
        const liked = btn.dataset.liked === "True";
        if (liked) btn.classList.add('liked');

        btn.addEventListener('click', async () => {
            const fqid = encodeURIComponent(btn.dataset.fqid);
            const url = `/${type}/${fqid}/like`;

            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': csrfToken
                },
                body: new URLSearchParams({ 'like': !btn.classList.contains('liked') }).toString()
            });

            if (!response.ok) return;

            const json = await response.json();
            btn.classList.toggle('liked');

            // Find and update the like count element
            const likesEl = likesElementGetter(btn);
            if (likesEl) {
                likesEl.textContent = likesElementFormatter(json['like_count']);
            }
        });
    });
}

async function loadComments(entryFqid, csrfToken) {
    const url = `/entry/${encodeURIComponent(entryFqid)}/comments`

    return await fetch(url, {
        method: 'GET',
        headers: {
            'X-CSRFToken': csrfToken
        },
    }).then(response => { 
        if(response.ok) { 
            return response.text();
        } 
        else {
            return null;
        }
    });
}

async function initCommentSection(entryEl, entryFqid, csrfToken) {
    const commentList = entryEl.querySelector('.comment-list');
    const commentInput = commentList.querySelector('.comment-input');
    const commentPostBtn = commentList.querySelector('.comment-submit-btn');
    commentPostBtn.addEventListener('click', async () => {
        if (commentInput.value.trim().length === 0)
            return;
        const url = `/entry/${encodeURIComponent(entryFqid)}/comment`
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'X-CSRFToken': csrfToken
            },
            body: new URLSearchParams({ 'content_type': 'text/plain', 'content': commentInput.value.trim()}).toString()
        });
        if (response.ok) {
            commentInput.value = '';
            const json = await response.json();
            commentList.outerHTML = json['html'];
            entryEl.querySelector('.comments-shares').innerText = `${json['comment_count']} comments`;
            initCommentSection(entryEl, entryFqid, csrfToken);
        }
    });

    initLikeButtons('.comment-like-btn', csrfToken, 'comment', (btn) => btn.closest('.comment-actions').querySelector('.comment-likes'), (count) => `${count}`);
}

function initPostMenus() {
    // Close post menus when clicking outside
    document.addEventListener('click', (e) => {
        document.querySelectorAll('.post-menu[open]').forEach(menu => {
            if (!menu.contains(e.target)) {
                menu.removeAttribute('open');
            }
        });
    });
}

function main() {
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    initLikeButtons('.entry-like-btn', csrfToken, 'entry', (btn) => btn.closest('.post-card').querySelector('.likes'), (count) => `👍 ${count}`);

    document.querySelectorAll('.comment-btn').forEach(commentBtn => {
        const entryFqid = commentBtn.dataset.fqid;
        const entryEl = commentBtn.closest('.post-card');
        commentBtn.addEventListener('click', async () => {
            const placeholder = entryEl.querySelector('.comment-placeholder')
            if (placeholder) {
                const comments = await loadComments(entryFqid, csrfToken);
                if(comments) {
                    placeholder.outerHTML = comments;
                    initCommentSection(entryEl, entryFqid, csrfToken);
                }
            }
            else {
                const commentList = entryEl.querySelector('.comment-list');
                const placeholder = document.createElement('div');
                placeholder.className = 'comment-placeholder';
                commentList.replaceWith(placeholder);
            }
        });
    });

    initPostMenus();
}