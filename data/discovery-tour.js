/* Guide interactif : découverte uniquement, sans action ni collecte propres. */
(()=>{"use strict";
const tr=window.PPDLanguage?.t||((s)=>s);
const $=id=>document.getElementById(id);
const open=$("ppd-tour-open"),panel=$("ppd-tour");
if(!open||!panel||document.body.dataset.artist)return;
const row=label=>[...document.querySelectorAll("#cards .tool-row")].find(r=>r.querySelector(".tool-heading")?.textContent.trim().startsWith(label));
const steps=[
 {title:tr("Faites connaissance avec le groupe"),copy:tr("Chaque fiche présente le nom, les styles, le drapeau et la provenance, ainsi qu’un texte de découverte. Cliquez sur le nom pour ouvrir la fiche individuelle ; la photo et son crédit figurent au-dessus."),target:()=>document.querySelector("#cards .ppd-discovery-summary")},
 {title:tr("Écoutez directement"),copy:tr("Appuyez sur Play dans le lecteur Bandcamp ou YouTube, sans activation préalable. Lancer un autre lecteur arrête le précédent. Aucun morceau ne démarre à l’ouverture du journal."),target:()=>row(tr("Écoutez")),missing:tr("Le lecteur n’est pas disponible pour la sélection actuelle ou a été désactivé dans les réglages de confidentialité.")},
 {title:tr("Retrouvez le groupe ailleurs"),copy:tr("Les pictogrammes ouvrent les réseaux officiels et plateformes musicales disponibles : site, Instagram, Bandcamp, YouTube, Spotify, Deezer et autres liens vérifiés."),target:()=>row(tr("Réseaux & plateformes"))},
 {title:tr("Explorez les sources"),copy:tr("Dans En savoir plus, ouvrez les articles, sites, informations discographiques ou sources complémentaires disponibles pour approfondir la découverte."),target:()=>row(tr("En savoir plus"))},
 {title:tr("Donnez votre avis"),copy:tr("Choisissez 👍 J’aime, 😐 Mitigé ou 👎 Pas mon style. Touchez la bulle 💬 pour préciser si vous connaissiez déjà le groupe ou ajouter un commentaire. Enregistrez vos précisions ; les commentaires sont modérés. Touchez de nouveau votre réaction pour la retirer."),target:()=>document.querySelector("#cards .ppd-community")},
 {title:tr("Partagez une découverte"),copy:tr("Utilisez WhatsApp, Facebook, X ou Autres pour partager le lien de la fiche. Autres ouvre le partage de votre appareil, ou copie le lien et le texte lorsque celui-ci n’est pas disponible."),target:()=>row(tr("Partager"))}
];
let position=0,highlight=null,scheduled=false;
const onDiscovery=()=>$("nav").querySelector('[data-page="all"]').getAttribute("aria-pressed")==="true";
function clear(){highlight?.classList.remove("ppd-tour-highlight");highlight=null}
function close(restore=true){if(panel.hidden)return;clear();panel.hidden=true;document.body.style.paddingBottom="";open.setAttribute("aria-expanded","false");if(restore&&onDiscovery()){open.focus({preventScroll:true});open.scrollIntoView({block:"nearest",behavior:"auto"})}}
function sync(){const visible=onDiscovery();open.hidden=!visible;if(!visible)close(false)}
function paint(scroll){if(panel.hidden)return;const step=steps[position];
 const target=step.target();if(target!==highlight){clear();highlight=target||null;highlight?.classList.add("ppd-tour-highlight")}
 $("ppd-tour-progress").textContent=tr("Étape ")+(position+1)+tr(" sur ")+steps.length;
 $("ppd-tour-bar").value=position+1;$("ppd-tour-bar").max=steps.length;
 $("ppd-tour-title").textContent=step.title;$("ppd-tour-copy").textContent=step.copy;
 const hint=$("ppd-tour-hint");hint.hidden=!!target;hint.textContent=target?"":step.missing||tr("Cette rubrique n’est pas visible avec la sélection actuelle. Vous pouvez ajuster les filtres ou poursuivre le guide.");
 $("ppd-tour-back").disabled=position===0;$("ppd-tour-next").textContent=position===steps.length-1?tr("Terminer"):tr("Suivant");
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
