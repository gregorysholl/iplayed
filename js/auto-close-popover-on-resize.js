const menu = document.getElementById("nav-menu");
const menuButton = document.querySelector('[popovertarget="nav-menu"]');
const query = matchMedia("(min-width: 684px)");

// The Popover API does not update ARIA state by itself, so keep the
// popovertarget button's aria-expanded in sync with the popover's open state
// (templates/partials/menu.html renders it as aria-expanded="false" initially).
// The popover element fires a `toggle` event with `newState` "open"/"closed"
// on every show/hide, including hidePopover() calls from the resize handler.
if (menu && menuButton) {
    menu.addEventListener("toggle", (event) => {
        menuButton.setAttribute("aria-expanded", event.newState === "open" ? "true" : "false");
        menuButton.toggleAttribute("data-open", event.newState === "open");
    });
}

query.addEventListener("change", (event) => {
    if (event.matches && menu?.checkVisibility()) {
        menu.hidePopover();
    }
})
