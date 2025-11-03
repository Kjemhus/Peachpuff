class ContentHandler {
    // class with methods to handle hiding and showing the input section based on what is selected
    constructor() {
        this.text_content = document.getElementById("text-input");
        this.image_content = document.getElementById("image-input-container");
        this.file_input = document.getElementById("file-input");
    }
    
    text_selected() {
        this.file_input.required = false;
        this.text_content.required = true;
        this.image_content.style.display = "none";
        this.text_content.style.display = "block";
    }

    markdown_selected() {
        this.file_input.required = false;
        this.text_content.required = true;
        this.image_content.style.display = "none";
        this.text_content.style.display = "block";
    }

    image_selected() {
        const has_preview = document.querySelector("#preview img") !== null;
        this.file_input.required = !has_preview;
        this.text_content.required = false;
        this.image_content.style.display = "block";
        this.text_content.style.display = "none";
    }
}


/*
    * image drag and drop functionality heavily inspired by:
    * https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/File_drag_and_drop#declaring_the_drop_target
    * accessed on october 18 2025
*/


class ImageHandler {
    // class to handle image drag and drop
    constructor() {
        this.preview = document.getElementById("preview");
        this.drop_zone= document.getElementById("drop-zone");
        this.clear_button = document.getElementById("clear-btn");
        this.file_input = document.getElementById("file-input");

        this.drop_zone.addEventListener("drop", this.drop_handler.bind(this));

        window.addEventListener("drop", (e) => {
            if ([...e.dataTransfer.items].some((item) => item.kind === "file")) {
                e.preventDefault();
            }
        });

        this.drop_zone.addEventListener("dragover", (e) => {
            const fileItems = [...e.dataTransfer.items].filter(
                (item) => item.kind === "file",
            );
            if (fileItems.length > 0) {
                e.preventDefault();
                if (fileItems.some((item) => item.type.startsWith("image/"))) {
                    e.dataTransfer.dropEffect = "copy";
                } else {
                    e.dataTransfer.dropEffect = "none";
                }
            }
        });

        window.addEventListener("dragover", (e) => {
            const fileItems = [...e.dataTransfer.items].filter(
                (item) => item.kind === "file",
            );
            if (fileItems.length > 0) {
                e.preventDefault();
                if (!this.drop_zone.contains(e.target)) {
                    e.dataTransfer.dropEffect = "none";
                }
            }
        });

        this.file_input.addEventListener("change", (e) => {
            if (this.is_image) {
                if (this.preview.querySelector("img")) {
                    alert("You can only upload one image. Clear it first.");
                    this.file_input.value = "";
                    return;
                }
                if (e.target.files.length > 1) {
                    alert("Only select one image");
                    return;
                }
            }
            this.display_images(e.target.files);
        });

        this.clear_button.addEventListener("click", () => {
            for (const img of this.preview.querySelectorAll("img")) {
                URL.revokeObjectURL(img.src);
            }
            this.preview.textContent = "";
            this.file_input.value = "";
        });
    }

    markdown_selected() {
        this.is_markdown = true;
        this.is_image = false;

    }

    image_selected() {
        this.is_markdown = false;
        this.is_image = true;
    }

    display_images(files) {
        for (const file of files) {
            if (file.type.startsWith("image/")) {
                const li = document.createElement("li");
                const img = document.createElement("img");
                img.src = URL.createObjectURL(file);
                img.alt = file.name;
                li.appendChild(img);
                li.appendChild(document.createTextNode(file.name));
                this.preview.appendChild(li);
            }
        }
    }

    drop_handler(ev) {
        ev.preventDefault();
        const files = [...ev.dataTransfer.items]
        .map((item) => item.getAsFile())
        .filter((file) => file);

        if (this.preview.querySelector("img")) {
            alert("You can only upload one image. Clear it first.");
            return;
        }

        if (files.length > 1) {
            alert("You can only upload one image at a time.");
            return;
        }

        this.display_images(files);
        const dataTransfer = new DataTransfer();
        dataTransfer.items.add(files[0]);
        this.file_input.files = dataTransfer.files;
    }
}

function main() {
    const content_handler = new ContentHandler;
    const image_handler = new ImageHandler;
    
    select_type = document.getElementById("content-type");
    this.select_type.addEventListener("change", (event) => {
        const selected_value = event.target.value;
        if (selected_value === "text") {
            content_handler.text_selected();
            console.log("text");
        }
        else if (selected_value === "markdown") {
            content_handler.markdown_selected();
            image_handler.markdown_selected();
            console.log("markdown");
        }
        else if (selected_value === "image") {
            content_handler.image_selected();
            image_handler.image_selected();
            console.log("image");
        }
        else {
            console.log("user selected invalid item in selector somehow");
        }
    });

    // for when we edit, we should check what it is and make sure in valid state
    if (select_type.value != "") {
        const selected_value = select_type.value;
        if (selected_value === "text") {
            content_handler.text_selected();
            console.log("text");
        }
        else if (selected_value === "markdown") {
            content_handler.markdown_selected();
            image_handler.markdown_selected();
            console.log("markdown");
        }
        else if (selected_value === "image") {
            content_handler.image_selected();
            image_handler.image_selected();
            console.log("image");
        }
    }
}


window.addEventListener('load', main);
