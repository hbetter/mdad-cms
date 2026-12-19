// Werkzeugleiste fuer Textfelder mit einfacher Formatierung
// (templates/_richtext_toolbar.html). Fuegt HTML-Tags um die Markierung
// ein; der Server laesst nur diese Tags durch (richtext.py).
(function () {
    "use strict";

    function replaceSelection(field, before, middle, after) {
        var start = field.selectionStart;
        var end = field.selectionEnd;
        var value = field.value;
        var text = before + middle + after;
        field.value = value.slice(0, start) + text + value.slice(end);
        field.focus();
        // Markierung auf den eingefassten Text setzen
        field.setSelectionRange(start + before.length, start + before.length + middle.length);
        field.dispatchEvent(new Event("input", { bubbles: true }));
    }

    var WRAP = {
        bold: ["<strong>", "</strong>", "fetter Text"],
        italic: ["<em>", "</em>", "kursiver Text"],
        underline: ["<u>", "</u>", "unterstrichener Text"],
        quote: ["<blockquote>", "</blockquote>", "Zitat"]
    };

    function apply(field, command) {
        var selected = field.value.slice(field.selectionStart, field.selectionEnd);
        if (WRAP[command]) {
            var w = WRAP[command];
            replaceSelection(field, w[0], selected || w[2], w[1]);
        } else if (command === "list") {
            // Jede markierte Zeile wird ein Aufzaehlungspunkt (alles in einer
            // Zeile, sonst entstehen durch die Zeilenumbrueche Leerzeilen).
            var lines = (selected || "Erster Punkt\nZweiter Punkt").split("\n")
                .map(function (line) { return line.trim(); })
                .filter(function (line) { return line; });
            replaceSelection(field, "", "<ul>" + lines.map(function (line) {
                return "<li>" + line + "</li>";
            }).join("") + "</ul>", "");
        } else if (command === "link") {
            var url = window.prompt("Adresse des Links (beginnt mit https://):", "https://");
            if (!url || url === "https://") { field.focus(); return; }
            replaceSelection(field, '<a href="' + url.replace(/"/g, "%22") + '">', selected || url, "</a>");
        } else if (command === "readmore") {
            if (field.value.indexOf("##") !== -1) {
                window.alert("Der Text enthält schon „##“. Es darf nur einen Trenner geben.");
                return;
            }
            replaceSelection(field, "", "##", "");
        }
    }

    document.querySelectorAll("[data-richtext-target]").forEach(function (toolbar) {
        var field = document.getElementById(toolbar.getAttribute("data-richtext-target"));
        if (!field) { return; }
        toolbar.addEventListener("click", function (event) {
            var button = event.target.closest("[data-richtext]");
            if (button) { apply(field, button.getAttribute("data-richtext")); }
        });
    });
})();
