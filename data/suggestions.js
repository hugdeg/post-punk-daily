(()=>{'use strict';
const form=document.getElementById('ppd-suggestion-form'),panel=document.getElementById('ppd-suggestion-panel');
if(!form||!panel||document.body.hasAttribute('data-artist'))return;
const status=document.getElementById('ppd-suggestion-status'),button=form.querySelector('button[type=submit]');
form.addEventListener('submit',async e=>{
 e.preventDefault();if(button.disabled)return;
 button.disabled=true; status.textContent='Envoi de la proposition…';
 try{
  const body={name:form.elements.artist.value,url:form.elements.link.value,website:form.elements.website.value};
  const r=await fetch('https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-suggestions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(12000)});
  if(r.status===202){form.reset();status.textContent='Merci ! Ta proposition sera examinée avant toute publication.';}
  else if(r.status===429)status.textContent='Le nombre de propositions est limité. Réessaie plus tard.';
  else if(r.status===400)status.textContent='Vérifie le nom et le lien HTTPS.';
  else status.textContent='Envoi indisponible. Réessaie plus tard.';
 }catch{status.textContent='Envoi indisponible. Réessaie plus tard.';}finally{button.disabled=false;}
});
panel.hidden=false;
})();
