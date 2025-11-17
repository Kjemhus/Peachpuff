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
        const relativeUrl = btn.dataset.entryUrl || btn.dataset.entry_url || "";
        const contentType = btn.dataset.contentType || "";
        const ct = (typeof contentType === "string") ? contentType : String(contentType || "");

        const is_image = ct.includes('image') || ct.includes('application');
        const isNodeAdmin = (btn.dataset.nodeAdmin === "true" || btn.dataset.node_admin === "true");
        // const full_url = window.location.origin + relativeUrl;
        const full_url = relativeUrl ? (window.location.origin + relativeUrl) : "";

        btn.addEventListener('click', (event) => {
            try {
                shareButtonClick(event, full_url, is_image, isNodeAdmin);
            } catch (err) {
                console.error("shareButtonClick error:", err);
            }
        });
    });
}

function shareButtonClick(event, url, is_image, isNodeAdmin) {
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

    if (is_image && isNodeAdmin) {
        const nodeLabel = document.createElement('p');
        nodeLabel.style.marginTop = '15px';
        nodeLabel.textContent = 'Share with connected nodes';
        box.appendChild(nodeLabel);
        
        const nodeBtn = document.createElement('button');
        nodeBtn.textContent = 'Send Now';
        nodeBtn.className = 'copy-btn';
        nodeBtn.style.width = '100%';
        nodeBtn.style.marginTop = '5px';

        const postCard = event.currentTarget.closest('.post-card');
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        nodeBtn.addEventListener('click', async () => {
            await handlePushNodesClick(postCard, csrfToken, nodeBtn);
            nodeBtn.textContent = 'Sent!';
            setTimeout(() => nodeBtn.textContent = 'Send Now', 2000);
        });

        const container = document.createElement('div');
        container.className = 'copy-container';
        container.appendChild(nodeBtn);
        box.appendChild(container);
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
    // initPushNodesButtons('.push-nodes-btn', csrfToken);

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
// ---------- admin push to nodes feature for images ----------
function initPushNodesButtons(selector, csrfToken) {
    document.querySelectorAll(selector).forEach(btn => {
        // visual hint: hides button if content isn't an image
        const content_type = btn.dataset.content_type || '';
        const is_image = content_type.includes('image') || content_type.includes('application');
        if (!is_image) {
            btn.style.display = 'none';
            return;
        }

        btn.addEventListener('click', async (event) => {
            // await handlePushNodesClick(event, csrfToken);
            const postCard = event.currentTarget.closest('.post-card');
            await handlePushNodesClick(postCard, csrfToken, event.currentTarget);
        });
    });
}

async function handlePushNodesClick(postCard, csrfToken, nodeBtn = null) {
    if (!postCard) {
        alert('Could not find post element.');
        return;
    }
    const shareBtn = postCard.querySelector('.share-btn');
    // const authorSerial = postCard.querySelector('.share-btn')?.dataset.entry_url?.split('/')[4];
    // const entrySerial = postCard.querySelector('.share-btn')?.dataset.entry_url?.split('/')[6];
    let authorSerial = shareBtn?.dataset.authorId || shareBtn?.dataset.author_id || null;
    let entrySerial  = shareBtn?.dataset.entryId  || shareBtn?.dataset.entry_id  || null;

    if ((!authorSerial || !entrySerial) && shareBtn?.dataset.entry_url) {
        const match = shareBtn.dataset.entry_url.match(/\/api\/authors\/([^\/]+)\/entries\/([^\/]+)/) ||
                      shareBtn.dataset.entry_url.match(/\/authors\/([^\/]+)\/entries\/([^\/]+)/);
        if (match) {
            authorSerial = authorSerial || match[1];
            entrySerial = entrySerial || match[2];
        }
    }

    if (!authorSerial || !entrySerial) {
        alert('Missing entry identification (author/entry).');
        return;
    }

    if (!confirm('Push this image to all connected remote nodes?')) return;
    
    let buttonToUpdate = nodeBtn || postCard.querySelector('.push-nodes-btn');
    let origHtml = null;
    if (buttonToUpdate) {
        buttonToUpdate.disabled = true;
        origHtml = buttonToUpdate.innerHTML;
        buttonToUpdate.innerHTML = 'Pushing…';
    }

    const url = `/api/authors/${authorSerial}/entries/${entrySerial}/share`;

    try {
        const resp = await fetch(url, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({})
        });

        if (!resp.ok) {
            const text = await resp.text();
            console.log(`Push failed: ${resp.status} ${text}`);
        } else {
            const data = await resp.json();
            console.log('Push successful:', data);
        }
    } catch (err) {
        console.error('Push exception:', err);
    } finally {
        if (buttonToUpdate) {
            buttonToUpdate.disabled = false;
            // buttonToUpdate.innerHTML = buttonToUpdate === nodeBtn ? 'Send Now' : buttonToUpdate.innerHTML;
            if (origHtml !== null) buttonToUpdate.innerHTML = origHtml;
        }
    }
}
