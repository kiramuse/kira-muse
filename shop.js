
    document.querySelectorAll('.art-card-image img').forEach(img => {
      const fallback = () => { img.hidden = true; img.nextElementSibling.hidden = false; };
      img.addEventListener('error', fallback);
      if (img.complete && !img.naturalWidth) fallback();
    });
    document.querySelectorAll('.nav a').forEach(link => {
      link.addEventListener('click', () => document.querySelector('.nav').classList.remove('open'));
    });
  