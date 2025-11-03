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

function initShareButtons(selector) {
    document.querySelectorAll(selector).forEach(btn => {
        const relativeUrl = btn.dataset.entry_url;
        const content_type = btn.dataset.content_type;
        const is_image = content_type.includes('image') || content_type.includes('application');
        const full_url = window.location.origin + relativeUrl;

        btn.addEventListener('click', (event) => {shareButtonClick(event, full_url, is_image)})
    });
}

function shareButtonClick(event, url, is_image) {
    const overlay = document.createElement('div');
    overlay.className = "overlay-effect";

    const box = document.createElement('div');
    box.className = "popup-box";

    // close button
    const closeBtn = document.createElement('button');
    closeBtn.textContent = '×';
    closeBtn.className = "popup-close-btn";
    closeBtn.addEventListener('click', () => document.body.removeChild(overlay));

    const title = document.createElement('p');
    title.textContent = 'Share this entry';

    box.appendChild(closeBtn);
    box.appendChild(title);
    box.appendChild(createCopyInput(url));

    if (is_image) {
        const shareImg = document.createElement('p');
        shareImg.textContent = 'Image link';
        box.appendChild(shareImg);
        box.appendChild(createCopyInput(url + '/image'));
    }

    overlay.appendChild(box);
    overlay.addEventListener('click', e => {
        if (e.target === overlay) {
            document.body.removeChild(overlay);
        }
    });

    document.body.appendChild(overlay);
}

function createCopyInput(displayUrl) {
    const container = document.createElement('div');
    container.className = "copy-container";

    const input = document.createElement('input');
    input.className = "copy-input";
    input.type = 'text';
    input.value = displayUrl;
    input.readOnly = true;

    const copyBtn = document.createElement('button');
    copyBtn.className = "copy-btn";
    copyBtn.textContent = 'Copy URL';
    copyBtn.addEventListener('click', () => {
        navigator.clipboard.writeText(displayUrl);
        copyBtn.textContent = 'Copied!';
        setTimeout(() => copyBtn.textContent = 'Copy URL', 2000);
    });

    container.appendChild(input);
    container.appendChild(copyBtn);
    return container;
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
    initShareButtons('.share-btn');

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
}
