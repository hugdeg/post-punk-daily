/* Shared menu for public secondary pages. No network or tracking. */
(()=>{"use strict";
const menu=document.querySelector("main>header #menu-toggle"),nav=document.querySelector("main>header #navigation-panel");
if(!menu||!nav)return;
const t=window.PPDLanguage?.t||((s)=>s);
const set=open=>{nav.hidden=!open;menu.setAttribute("aria-expanded",String(open));menu.setAttribute("aria-label",t(open?"Fermer le menu":"Ouvrir le menu"))};
menu.addEventListener("click",()=>set(nav.hidden));
document.addEventListener("keydown",event=>{if(event.key==="Escape"&&!nav.hidden){set(false);menu.focus()}});
if(window.PPDLanguage?.en){const link=document.querySelector(".ppd-home-link");if(link)link.href="../en/";nav.querySelector("a").href="../en/"}
set(false);
})();
