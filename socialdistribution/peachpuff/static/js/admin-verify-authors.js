class ButtonHandler {
    constructor() {
        this.csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value; 

        const users = document.querySelectorAll(".author-row");
        console.log(users);
        for (const user of users) {
            const accept_btn = user.querySelector(".accept-btn");
            const reject_btn = user.querySelector(".reject-btn");
            accept_btn.addEventListener('click', this.submit_accept.bind(this));
            reject_btn.addEventListener('click', this.submit_reject.bind(this));
        }
    }

    async submit_accept(event) {
        event.preventDefault();
        const username = event.target.dataset.username;
        console.log("Accepted user:", username);
        this.upload_data(event, username, "accept");
    }

    async submit_reject(event) {
        event.preventDefault();
        const username = event.target.dataset.username;
        console.log("Rejected user:", username);
        this.upload_data(event, username, "reject");
    }

    async upload_data(event, username, type) {
        const form_data = new FormData();
        form_data.append('username', username);
        form_data.append('type', type);

        const response = await fetch("/admin-panel/verify/", {
            method: 'POST',
            headers: {
                'X-CSRFToken': this.csrfToken
            },
            body: form_data
        });

        if (response.ok) {
            const row = event.target.closest(".author-row");
            if (row) {
                row.remove();
            }
        }

    }
}


function main() {
    const handler = new ButtonHandler;
}

window.addEventListener("load", main);
