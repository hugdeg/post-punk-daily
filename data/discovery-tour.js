/* Guide interactif : découverte uniquement, sans action ni collecte propres. */
(()=>{"use strict";
const $=id=>document.getElementById(id);
const open=$("ppd-tour-open"),panel=$("ppd-tour");
if(!open||!panel||document.body.dataset.artist)return;
const row=label=>[...document.querySelectorAll("#cards .tool-row")].find(r=>r.querySelector(".tool-heading")?.textContent.trim().startsWith(label));
const steps=[
 {title:"Trouvez votre prochaine découverte",copy:"Recherchez un nom ou un style, filtrez par genre, date ou pays, puis choisissez l’ordre d’affichage. Le compteur reflète votre sélection.",target:()=>$("navigation-panel").querySelector(".filters"),filters:true},
 {title:"Faites connaissance avec le groupe",copy:"Chaque fiche présente le nom, les styles, le drapeau et la provenance, ainsi qu’un texte de découverte. Cliquez sur le nom pour ouvrir la fiche individuelle ; la photo et son crédit figurent au-dessus.",target:()=>document.querySelector("#cards .ppd-discovery-summary")},
 {title:"Écoutez directement",copy:"Appuyez sur Play dans le lecteur Bandcamp ou YouTube, sans activation préalable. Lancer un autre lecteur arrête le précédent. Aucun morceau ne démarre à l’ouverture du journal.",target:()=>row("Écoutez"),missing:"Le lecteur n’est pas disponible pour la sélection actuelle ou a été désactivé dans les réglages de confidentialité."},
 {title:"Retrouvez le groupe ailleurs",copy:"Les pictogrammes ouvrent les réseaux officiels et plateformes musicales disponibles : site, Instagram, Bandcamp, YouTube, Spotify, Deezer et autres liens vérifiés.",target:()=>row("Réseaux & plateformes")},
 {title:"Explorez les sources",copy:"Dans En savoir plus, ouvrez les articles, sites, informations discographiques ou sources complémentaires disponibles pour approfondir la découverte.",target:()=>row("En savoir plus")},
 {title:"Donnez votre avis",copy:"Choisissez 👍 J’aime, 😐 Mitigé ou 👎 Pas mon style. Touchez la bulle 💬 pour préciser si vous connaissiez déjà le groupe ou ajouter un commentaire. Enregistrez vos précisions ; les commentaires sont modérés. Touchez de nouveau votre réaction pour la retirer.",target:()=>document.querySelector("#cards .ppd-community")},
 {title:"Partagez une découverte",copy:"Utilisez WhatsApp, Facebook, X ou Autres pour partager le lien de la fiche. Autres ouvre le partage de votre appareil, ou copie le lien et le texte lorsque celui-ci n’est pas disponible.",target:()=>row("Partager")},
 {title:"Gardez la maîtrise de vos réglages",copy:"En bas du journal, vous pouvez désactiver la mesure d’audience. Le lien Confidentialité et droits permet également de désactiver les lecteurs externes. Vos choix restent mémorisés dans ce navigateur.",target:()=>document.querySelector(".ppd-privacy-settings")}
];
let position=0,highlight=null,openedMenu=false,scheduled=false;
const onDiscovery=()=>$("nav").querySelector('[data-page="all"]').getAttribute("aria-pressed")==="true";
function clear(){highlight?.classList.remove("ppd-tour-highlight");highlight=null}
function close(restore=true){if(panel.hidden)return;clear();panel.hidden=true;document.body.style.paddingBottom="";open.setAttribute("aria-expanded","false");if(openedMenu&&mobileMenu.matches&&menuToggle.getAttribute("aria-expanded")==="true")setMenu(false);openedMenu=false;if(restore&&onDiscovery()){open.focus({preventScroll:true});open.scrollIntoView({block:"nearest",behavior:"auto"})}}
function sync(){const visible=onDiscovery();open.hidden=!visible;if(!visible)close(false)}
function paint(scroll){if(panel.hidden)return;const step=steps[position];
 if(step.filters&&mobileMenu.matches&&menuToggle.getAttribute("aria-expanded")!=="true"){setMenu(true);openedMenu=true}
 const target=step.target();if(target!==highlight){clear();highlight=target||null;highlight?.classList.add("ppd-tour-highlight")}
 $("ppd-tour-progress").textContent="Étape "+(position+1)+" sur "+steps.length;
 $("ppd-tour-bar").value=position+1;$("ppd-tour-bar").max=steps.length;
 $("ppd-tour-title").textContent=step.title;$("ppd-tour-copy").textContent=step.copy;
 const hint=$("ppd-tour-hint");hint.hidden=!!target;hint.textContent=target?"":step.missing||"Cette rubrique n’est pas visible avec la sélection actuelle. Vous pouvez ajuster les filtres ou poursuivre le guide.";
 $("ppd-tour-back").disabled=position===0;$("ppd-tour-next").textContent=position===steps.length-1?"Terminer":"Suivant";
 if(scroll&&target){const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;target.scrollIntoView({block:"start",behavior:reduced?"auto":"smooth"})}
}
function move(n){position=Math.max(0,Math.min(steps.length-1,n));paint(true);$("ppd-tour-title").focus({preventScroll:true})}
open.addEventListener("click",()=>{if(!panel.hidden){close();return}position=0;document.body.style.paddingBottom="65dvh";panel.hidden=false;open.setAttribute("aria-expanded","true");paint(true);$("ppd-tour-title").focus({preventScroll:true})});
$("ppd-tour-close").addEventListener("click",()=>close());
$("ppd-tour-back").addEventListener("click",()=>move(position-1));
$("ppd-tour-next").addEventListener("click",()=>position===steps.length-1?close():move(position+1));
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!panel.hidden){e.preventDefault();e.stopImmediatePropagation();close()}},true);
$("nav").addEventListener("click",sync);
const observer=new MutationObserver(()=>{if(scheduled||panel.hidden)return;scheduled=true;requestAnimationFrame(()=>{scheduled=false;paint(false)})});
observer.observe($("cards"),{childList:true,subtree:true});
sync();
})();
