(()=>{'use strict';
const tr=window.PPDLanguage?.t||((s)=>s);
const form=document.getElementById('ppd-suggestion-form'),panel=document.getElementById('ppd-suggestion-panel');
const INTAKE_ENABLED=false; // Reopen only after immediate notification and complete admin acceptance tests.
if(!INTAKE_ENABLED||!form||!panel||document.body.hasAttribute('data-artist'))return;
const nickname=form.elements.nickname,remember=document.getElementById('ppd-suggestion-remember'),storageKey='ppd-suggestion-nickname';
try{const saved=localStorage.getItem(storageKey);if(saved)nickname.value=saved}catch{}
remember.addEventListener('change',()=>{if(!remember.checked)try{localStorage.removeItem(storageKey)}catch{}});
const status=document.getElementById('ppd-suggestion-status'),button=form.querySelector('button[type=submit]');
form.addEventListener('submit',async e=>{
 e.preventDefault();if(button.disabled)return;
 button.disabled=true; status.textContent=tr("Envoi de la proposition…");
 try{
  const body={name:form.elements.artist.value,nickname:nickname.value,url:form.elements.link.value,website:form.elements.website.value};
  const r=await fetch('https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-suggestions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(12000)});
  if(r.status===202){const nick=nickname.value.trim(),save=remember.checked;try{if(save)localStorage.setItem(storageKey,nick);else localStorage.removeItem(storageKey)}catch{}form.reset();remember.checked=save;if(save)nickname.value=nick;status.textContent=tr("Merci ! Ta proposition sera examinée avant toute publication.");}
  else if(r.status===429)status.textContent=tr("Le nombre de propositions est limité. Réessaie plus tard.");
  else if(r.status===400)status.textContent=tr("Vérifie le pseudonyme (2 à 32 caractères, lettres, chiffres, espaces, tirets) ainsi que le nom et le lien HTTPS.");
  else status.textContent=tr("Envoi indisponible. Réessaie plus tard.");
 }catch{status.textContent=tr("Envoi indisponible. Réessaie plus tard.");}finally{button.disabled=false;}
});
panel.hidden=false;
})();
