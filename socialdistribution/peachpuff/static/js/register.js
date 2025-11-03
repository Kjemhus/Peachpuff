class Registerform {

    constructor() {
        this.username_input = document.getElementById("username-input");
        this.password_input = document.getElementById("password-input");
        this.registration_form = document.getElementById("registration-form");
        this.username_error = document.getElementById("invalid-username");

        this.csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value; 

        this.registration_form.addEventListener('submit', this.on_submit.bind(this));
    }

    async on_submit(event) {
        event.preventDefault();
        const formData = new FormData(this.registration_form);
        console.log(formData);

        const response = await fetch("/register/", {
            method: 'POST',
            headers: {
                'X-CSRFToken': this.csrfToken
            },
            body: formData
        });
        if (response.ok) {
            const data = await response.json();
            console.log(data)
            // go to stream view
            window.location.href = '/';
        } else {
            const data = await response.json();
            console.log(data)
            this.username_error.style.display = "block";

        }
    }

}


function main() {
    const registration_form = new Registerform();
}


window.addEventListener("load", main);
