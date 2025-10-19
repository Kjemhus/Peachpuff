/*
    * image drag and drop functionality heavily inspired by:
    * https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/File_drag_and_drop#declaring_the_drop_target
    * accessed on october 18 2025
*/


function main() {
    const select_type = document.getElementById("content-type");
    const text_content = document.getElementById("text-input");
    const image_content = document.getElementById("image-input");
    const dropZone = document.getElementById("drop-zone");
    const preview = document.getElementById("preview");
    dropZone.addEventListener("drop", dropHandler);

    function displayImages(files) {
      for (const file of files) {
        if (file.type.startsWith("image/")) {
          const li = document.createElement("li");
          const img = document.createElement("img");
          img.src = URL.createObjectURL(file);
          img.alt = file.name;
          li.appendChild(img);
          li.appendChild(document.createTextNode(file.name));
          preview.appendChild(li);
        }
      }
    }

    function dropHandler(ev) {
      ev.preventDefault();
      const files = [...ev.dataTransfer.items]
        .map((item) => item.getAsFile())
        .filter((file) => file);
      displayImages(files);
    }

    window.addEventListener("drop", (e) => {
      if ([...e.dataTransfer.items].some((item) => item.kind === "file")) {
        e.preventDefault();
      }
    });
    dropZone.addEventListener("dragover", (e) => {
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
            if (!dropZone.contains(e.target)) {
                e.dataTransfer.dropEffect = "none";
            }
        }
    });

    const fileInput = document.getElementById("file-input");
    fileInput.addEventListener("change", (e) => {
      displayImages(e.target.files);
    });

    const clearBtn = document.getElementById("clear-btn");
    clearBtn.addEventListener("click", () => {
      for (const img of preview.querySelectorAll("img")) {
        URL.revokeObjectURL(img.src);
      }
      preview.textContent = "";
    });

    select_type.addEventListener("change", (event) => {
        const selected_value = event.target.value;
        // console.log(selected_value);
        if (selected_value === "text") {
            console.log("setting as text");
            text_content.style.display = "block"
            text_content.required = true;
            image_content.style.display = "none"
            fileInput.required = false;
        }
        else if (selected_value === "markdown") {
            console.log("setting as markdown");
            text_content.style.display = "block"
            text_content.required = true;
            image_content.style.display = "none"
            fileInput.required = false;
        }
        else if (selected_value === "image") {
            console.log("setting as image");
            text_content.style.display = "none"
            text_content.required = false;
            image_content.style.display = "block"
            fileInput.required = true;
        }
        else {
            console.log("user selected invalid");
        }
    });
}


window.addEventListener('load', main);
