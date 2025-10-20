import { marked } from "marked"; // Import the markdown converter

// Handle rendering
window.addEventListener('load', () => {
    const contentDivs = document.getElementsByClassName('markdown-content');
    const renderer = new marked.Renderer();
    for (const contentDiv of contentDivs) {
        const markdownText = contentDiv.innerHTML;
        const htmlOutput = marked(markdownText, { renderer });
        contentDiv.innerHTML = htmlOutput;
    }
});
