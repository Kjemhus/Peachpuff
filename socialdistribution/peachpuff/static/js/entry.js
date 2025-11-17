window.addEventListener('load', main);

function initLikeButtons(selector, csrfToken, type, likesElementGetter, likesElementFormatter) {
    document.querySelectorAll(selector).forEach(btn => {
        const liked = btn.dataset.liked.toLowerCase() === "true";
        if (liked) btn.classList.add('liked');

        btn.addEventListener('click', async () => {
            const authorSerial = document.getElementById('author-serial');
            if (!authorSerial) return;

            const fqid = btn.dataset.fqid;
            const liking = !btn.classList.contains('liked');
            const url = liking ? `/api/authors/${authorSerial.value}/liked` : `/api/authors/${authorSerial.value}/liked/${encodeURIComponent(fqid)}`;
            const method = liking ? 'POST' : 'DELETE';
            const body = liking ? new URLSearchParams({ 'type': 'like', 'object': fqid }).toString() : '';

            const response = await fetch(url, {
                method: method,
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': csrfToken
                },
                body: body
            });

            if (!response.ok) return;
            btn.classList.toggle('liked');

            // Find and update the like count element
            const likesEl = likesElementGetter(btn);
            if (likesEl) {
                let url;
                if (type === 'entry') {
                    url = `${fqid}/likes?`;
                }
                else {
                    const entryFqid = btn.closest('.post-card')?.querySelector('.comment-btn')?.dataset.fqid;
                    url = `${entryFqid}/comments/${encodeURIComponent(fqid)}/likes?`;
                }
                const response = await fetch(url + new URLSearchParams({'size': 1}), {
                    method: 'GET',
                    headers: {
                        'X-CSRFToken': csrfToken
                    }
                });
                if (response.ok) {
                    const json = await response.json();
                    likesEl.textContent = likesElementFormatter(json.count);
                }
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

async function createCommentDOM(comment, csrfToken) {
    const authorSerial = document.getElementById('author-serial');
    let liked = false;
    if (authorSerial) {
        liked = (await fetch(`/api/authors/${document.getElementById('author-serial').value}/liked/${comment.id}`, {
                    method: 'GET',
                    headers: {
                        'X-CSRFToken': csrfToken
                    }
                })).status === 200;
    }
    return `
    <div class="comment">
        <div class="comment-info">
                <span>
                    <strong>${comment.author.displayName}</strong> <span class="comment-time">${formatTimeSince(comment.published)}</span> <br>
                    ${ comment.comment }
                </span>
            </div>
            <div class="comment-actions">
                <button class="comment-like-btn like-btn" data-fqid="${ comment.id }" data-liked="${ liked }">
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-heart-icon lucide-heart"><path d="M2 9.5a5.5 5.5 0 0 1 9.591-3.676.56.56 0 0 0 .818 0A5.49 5.49 0 0 1 22 9.5c0 2.29-1.5 4-3 5.5l-5.492 5.313a2 2 0 0 1-3 .019L5 15c-1.5-1.5-3-3.2-3-5.5"/></svg>
                </button>
                <span class="comment-likes">${ comment.likes.count }</span>
            </div>
    </div>
    `
}

async function loadComments(page, entryEl, entryFqid, csrfToken) {
    const url = `/api/entries/${encodeURIComponent(entryFqid)}/comments?size=10&page=${page}`

    return await fetch(url, {
        method: 'GET',
        headers: {
            'X-CSRFToken': csrfToken
        },
    }).then(async (response) => { 
        if(response.ok) { 
            const commentsData = await response.json();
            const container = document.createElement('div');
            container.classList.add('comment-list');
            container.dataset.pageNumber = commentsData.page_number;
            container.innerHTML = `
            <div class="comment-editor">
                <textarea class="comment-input" placeholder="Add a comment..."></textarea>
                <button class="comment-submit-btn">Post</button>
            </div>`;
            container.innerHTML += await Promise.all(commentsData.src.map(async (comment) => await createCommentDOM(comment, csrfToken))).then(comments => comments.join(''));
            const nPages = Math.ceil(commentsData.count / commentsData.size);
            container.innerHTML += `
            <div class="pagination-controls">
                <button class="prev-btn" ${commentsData.page_number === 1 ? 'disabled' : ''}>Previous</button>
                <span class="page-info">${commentsData.page_number}/${nPages}</span>
                <button class="next-btn" ${commentsData.page_number === nPages ? 'disabled' : ''}>Next</button>
            </div>`;
            entryEl.querySelector('.comments-shares').innerText = `${commentsData.count} comments`;
            return container;
        } 
        else {
            return null;
        }
    });
}

async function initCommentSection(entryEl, entryFqid, csrfToken) {
    const refresh = async function(pageNumber) {
        const comments = await loadComments(pageNumber, entryEl, entryFqid, csrfToken);
        commentList.replaceWith(comments)
        initCommentSection(entryEl, entryFqid, csrfToken);
    };

    const commentList = entryEl.querySelector('.comment-list');
    const commentInput = commentList.querySelector('.comment-input');
    const commentPostBtn = commentList.querySelector('.comment-submit-btn');
    commentPostBtn.addEventListener('click', async () => {
        const authorSerial = document.getElementById('author-serial');
        if (commentInput.value.trim().length === 0 || !authorSerial)
            return;
        const url = `/api/authors/${authorSerial.value}/commented`;
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'X-CSRFToken': csrfToken
            },
            body: new URLSearchParams({ 'type': 'comment', 'content_type': 'text/plain', 'comment': commentInput.value.trim(), 'entry': entryFqid}).toString()
        });
        if (response.ok) {
            commentInput.value = '';
            refresh(1);
        }
    });

    const pageNumber = parseInt(commentList.dataset.pageNumber);
    const prevBtn = commentList.querySelector('.prev-btn');
    const nextBtn = commentList.querySelector('.next-btn');
    prevBtn.addEventListener('click', async () => {
        refresh(pageNumber - 1);
    });

    nextBtn.addEventListener('click', async() => {
        refresh(pageNumber + 1);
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
                const comments = await loadComments(1, entryEl, entryFqid, csrfToken);
                if(comments) {
                    placeholder.replaceWith(comments);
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
