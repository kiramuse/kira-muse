(()=>{const button=document.querySelector(".mobile-toggle"),nav=document.querySelector("#primary-navigation");if(!button||!nav)return;const set=(open)=>{nav.classList.toggle("open",open);button.setAttribute("aria-expanded",String(open));};button.addEventListener("click",()=>set(!nav.classList.contains("open")));nav.addEventListener("click",e=>{if(e.target.closest("a"))set(false);});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&nav.classList.contains("open")){set(false);button.focus();}});})();

/* Optional Google Analytics 4; never load the tag before opt-in. */
(() => {
  "use strict";
  const id = "G-YL432GJQ7Y";
  const key = "kira-muse-analytics-choice-v1";
  const disableKey = "ga-disable-" + id;
  const denied = {analytics_storage:"denied",ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied"};
  let choice = null, loaded = false;
  try { choice = localStorage.getItem(key); } catch (_) {}
  if (navigator.globalPrivacyControl === true) choice = "denied";
  window[disableKey] = choice !== "granted";
  const remember = value => { choice = value; try { localStorage.setItem(key,value); } catch (_) {} };
  function removeCookies() {
    document.cookie.split(";").forEach(part => {
      const name = part.split("=")[0].trim();
      if (/^_ga(?:_|$)/.test(name)) {
        document.cookie = name + "=; Max-Age=0; path=/; Secure; SameSite=Lax";
        document.cookie = name + "=; Max-Age=0; path=/; domain=" + location.hostname + "; Secure; SameSite=Lax";
      }
    });
  }
  function start() {
    if (loaded || choice !== "granted" || navigator.globalPrivacyControl === true) return;
    loaded = true;
    window[disableKey] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = window.gtag || function(){ window.dataLayer.push(arguments); };
    window.gtag("consent","default",denied);
    window.gtag("consent","update",{...denied,analytics_storage:"granted"});
    window.gtag("js",new Date());
    const page = new URL(location.origin + location.pathname);
    const original = new URL(location.href);
    for (const field of ["utm_source","utm_medium","utm_campaign","utm_content","utm_term","utm_id"]) {
      const value = original.searchParams.get(field);
      if (value && /^[a-zA-Z0-9 _.-]{1,100}$/.test(value)) page.searchParams.set(field,value);
    }
    window.gtag("config",id,{
      allow_google_signals:false,allow_ad_personalization_signals:false,
      cookie_domain:location.hostname,cookie_flags:"SameSite=Lax;Secure",
      page_location:page.href,
      page_referrer:document.referrer ? (() => {try {const u=new URL(document.referrer);return u.origin+u.pathname;}catch(_){return "";}})() : ""
    });
    const script = document.createElement("script");
    script.async = true;
    script.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(id);
    document.head.append(script);
  }

  /* Merchandise collection interest; existing GA4 click rules handle storefront and artwork. */
  const merchandiseTypes = new Map([
    ["tote bags", "tote_bags"], ["throw pillows", "throw_pillows"],
    ["fleece blankets", "fleece_blankets"], ["coffee mugs", "coffee_mugs"],
    ["spiral notebooks", "spiral_notebooks"]
  ]);
  function recordMerchandiseClick(event) {
    if (!loaded || choice !== "granted" || window[disableKey] ||
        navigator.globalPrivacyControl === true || typeof window.gtag !== "function") return;
    if (event.type === "auxclick" && event.button !== 1) return;
    const link = event.target instanceof Element ? event.target.closest("a[href]") : null;
    if (!link) return;
    try {
      const url = new URL(link.href);
      if (url.protocol !== "https:" || url.hostname !== "pixels.com") return;
      const match = /^\/profiles\/kira-muse\/shop\/([^/]+)\/?$/.exec(url.pathname);
      if (!match) return;
      const category = merchandiseTypes.get(decodeURIComponent(match[1]).replace(/\+/g, " ").toLowerCase());
      if (!category) return;
      window.gtag("event", "merchandise_click", {
        send_to: id, merchandise_category: category,
        link_url: url.origin + url.pathname, link_domain: url.hostname,
        outbound: true
      });
    } catch (_) { /* Never interfere with shopping navigation. */ }
  }
  document.addEventListener("click", recordMerchandiseClick);
  document.addEventListener("auxclick", recordMerchandiseClick);


  function installInquiryTracking(doc, canTrack, send, request, formData) {
  const endpoint="https://formspree.io/f/mqpqvkbb";
  const categories=new Map([
    ["Kira Muse — Commission / Commercial Inquiry","partnership_commercial"],
    ["Kira Muse — Art Concierge Request","art_recommendation"],
    ["Kira Muse — Purchase inquiry: Grace in Bloom","original_grace_in_bloom"],
    ["Kira Muse — Purchase inquiry: Before the World Sees Her","original_before_the_world_sees_her"]
  ]);
  for(const form of doc.querySelectorAll('form[method="POST"]')){
    if(form.getAttribute("action")!==endpoint)continue;
    const subject=form.querySelector('input[name="_subject"]');
    const category=subject&&categories.get(subject.value);
    const button=form.querySelector('button[type="submit"]');
    if(!category||!button)continue;
    let pending=false, standard=false;
    const status=doc.createElement("p");
    status.className="form-note";
    status.setAttribute("role","status");
    status.setAttribute("aria-live","polite");
    const fallback=doc.createElement("button");
    fallback.type="button";fallback.className="btn btn-secondary";
    fallback.textContent="Use standard submission instead";
    fallback.hidden=true;
    button.after(status,fallback);
    fallback.addEventListener("click",()=>{
      standard=true;fallback.hidden=true;
      status.textContent="Standard submission selected. If you already received confirmation, do not send again.";
      button.focus();
    });
    form.addEventListener("submit",async event=>{
      if(pending){event.preventDefault();return;}
      if(standard||!canTrack())return;
      if(event.defaultPrevented)return;
      event.preventDefault();
      pending=true;button.disabled=true;fallback.hidden=true;
      status.textContent="Sending your inquiry…";
      try {
        const response=await request(endpoint,{method:"POST",body:formData(form),headers:{Accept:"application/json"},credentials:"omit",redirect:"error"});
        if(!response.ok) {
          status.textContent="Your inquiry was not confirmed. Please check your details or use standard submission.";
          fallback.hidden=false;
          return;
        }
        const result=await response.json();
        if(!result||result.ok!==true||result.error||(Array.isArray(result.errors)&&result.errors.length)){
          status.textContent="We could not confirm your inquiry. If you received confirmation, do not send it again. Otherwise, use standard submission if needed.";
          fallback.hidden=false;
          return;
        }
        status.textContent="Thank you! Your inquiry was received. Response times may vary.";
        form.reset();
        try {if(canTrack())send(category);}catch(_){/* Analytics never changes a successful submission. */}
      }catch(_){
        status.textContent="We could not confirm delivery. If you received confirmation, do not send again. Otherwise, use standard submission if needed.";
        fallback.hidden=false;
      }finally{pending=false;button.disabled=false;}
    });
  }
}
  installInquiryTracking(document,
    () => loaded && choice === "granted" && !window[disableKey] && navigator.globalPrivacyControl !== true && typeof window.gtag === "function",
    category => window.gtag("event", "inquiry_success", {send_to:id, inquiry_category:category}),
    (url, options) => fetch(url, options), form => new FormData(form));

  const panel = document.createElement("section");
  panel.className = "muse-analytics-panel";
  panel.setAttribute("aria-label","Optional website analytics");
  panel.hidden = choice !== null;
  const title = document.createElement("p");
  const strong = document.createElement("strong"); strong.textContent = "Your analytics preferences"; title.append(strong);
  const copy = document.createElement("p");
  copy.textContent = "Optional Google Analytics helps us understand visits, shopping-link clicks and confirmed inquiry submissions. Allow analytics or decline. Either choice lets you use the website. ";
  const policy = document.createElement("a"); policy.href = "/privacy"; policy.textContent = "Privacy policy."; copy.append(policy);
  const actions = document.createElement("div"); actions.className = "muse-analytics-actions";
  const allow = document.createElement("button"); allow.type="button"; allow.textContent="Allow analytics";
  const decline = document.createElement("button"); decline.type="button"; decline.textContent="Decline";
  actions.append(allow,decline);panel.append(title,copy,actions);document.body.append(panel);
  const preferences = document.createElement("button"); preferences.type="button"; preferences.className="muse-analytics-preferences"; preferences.textContent="Analytics preferences";
  preferences.setAttribute("aria-expanded",String(!panel.hidden));
  (document.querySelector(".policy-links") || document.querySelector("footer") || document.body).append(preferences);
  const close = () => { panel.hidden=true; preferences.setAttribute("aria-expanded","false"); };
  preferences.addEventListener("click",()=>{panel.hidden=!panel.hidden;preferences.setAttribute("aria-expanded",String(!panel.hidden));if(!panel.hidden)allow.focus();});
  allow.addEventListener("click",()=>{if(navigator.globalPrivacyControl===true)return;remember("granted");close();start();preferences.focus({preventScroll:true});});
  decline.addEventListener("click",()=>{
    remember("denied"); window[disableKey]=true; removeCookies();close();
    if (loaded) { location.reload(); return; }
    preferences.focus({preventScroll:true});
  });
  window.addEventListener("storage", e=>{if(e.key===key && e.newValue!==choice){window[disableKey]=true;location.reload();}});
  if(navigator.globalPrivacyControl===true){allow.disabled=true;copy.textContent="Your browser privacy preference is enabled. Google Analytics is off. ";copy.append(policy);removeCookies();}
  else if(choice==="granted")start();
})();
