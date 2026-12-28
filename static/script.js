(function () {
  var PHONE = '919082140282',
      UPI_ID = 'richasaw07-2@okhdfcbank',
      UPI_NAME = 'Lolas Tasty Bites',
      cart = [];

  function $(x) {
    return document.getElementById(x);
  }

  var chocolateIntro = $('chocolate-intro'),
      chocolateBreak = $('chocolate-break'),
      chocolateIntroSkip = $('chocolate-intro-skip');

  if (chocolateIntro && chocolateBreak && chocolateIntroSkip &&
      !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
    var introFinished = false,
        rotationX = 16,
        rotationY = -10,
        activePointer = null,
        pointerStartX = 0,
        pointerStartY = 0,
        pointerStartRotationX = rotationX,
        pointerStartRotationY = rotationY,
        pointerMoved = false,
        suppressChocolateClick = false;

    function finishChocolateIntro(showWelcomeSplash) {
      if (introFinished) return;
      introFinished = true;
      chocolateIntro.hidden = true;
      chocolateIntro.classList.remove('is-breaking');
      document.body.classList.remove('chocolate-intro-open');
      $('hero-eyebrow-text').textContent = 'WELCOME TO LOLAS TASTY BITES';
      $('hero-eyebrow').classList.add('is-welcome');

      var heroHeading = $('top').querySelector('h1');
      if (!showWelcomeSplash) {
        heroHeading.focus();
        return;
      }

      var welcomeSplash = $('welcome-splash');
      document.body.classList.add('welcome-splash-open');
      welcomeSplash.hidden = false;
      welcomeSplash.setAttribute('aria-hidden', 'false');
      welcomeSplash.classList.add('is-visible');
      window.setTimeout(function () {
        welcomeSplash.classList.remove('is-visible');
        welcomeSplash.hidden = true;
        welcomeSplash.setAttribute('aria-hidden', 'true');
        document.body.classList.remove('welcome-splash-open');
        heroHeading.focus();
      }, 2500);
    }

    function revealChocolateWebsite(event) {
      if (suppressChocolateClick) {
        suppressChocolateClick = false;
        event.preventDefault();
        return;
      }
      if (introFinished || chocolateBreak.disabled) return;
      chocolateBreak.disabled = true;
      chocolateIntroSkip.disabled = true;
      chocolateIntro.classList.add('is-breaking');
      window.setTimeout(function () {
        finishChocolateIntro(true);
      }, 1200);
    }

    function startChocolateRotation(event) {
      if (chocolateBreak.disabled || !event.isPrimary ||
          (event.button !== undefined && event.button !== 0)) return;
      activePointer = event.pointerId;
      pointerStartX = event.clientX;
      pointerStartY = event.clientY;
      pointerStartRotationX = rotationX;
      pointerStartRotationY = rotationY;
      pointerMoved = false;
      chocolateBreak.classList.add('is-rotating');
      chocolateBreak.setPointerCapture(event.pointerId);
    }

    function rotateChocolate(event) {
      if (event.pointerId !== activePointer) return;
      var deltaX = event.clientX - pointerStartX,
          deltaY = event.clientY - pointerStartY;
      if (Math.abs(deltaX) > 3 || Math.abs(deltaY) > 3) {
        pointerMoved = true;
      }
      if (!pointerMoved) return;
      rotationX = pointerStartRotationX + deltaY * 0.8;
      rotationY = pointerStartRotationY + deltaX * 0.8;
      chocolateBreak.style.setProperty('--chocolate-rotate-x', rotationX + 'deg');
      chocolateBreak.style.setProperty('--chocolate-rotate-y', rotationY + 'deg');
      event.preventDefault();
    }

    function stopChocolateRotation(event) {
      if (event.pointerId !== activePointer) return;
      if (pointerMoved) {
        suppressChocolateClick = true;
        window.setTimeout(function () {
          suppressChocolateClick = false;
        }, 0);
      }
      activePointer = null;
      chocolateBreak.classList.remove('is-rotating');
    }

    chocolateIntro.hidden = false;
    document.body.classList.add('chocolate-intro-open');
    chocolateBreak.focus();
    chocolateBreak.addEventListener('pointerdown', startChocolateRotation);
    chocolateBreak.addEventListener('pointermove', rotateChocolate);
    chocolateBreak.addEventListener('pointerup', stopChocolateRotation);
    chocolateBreak.addEventListener('pointercancel', stopChocolateRotation);
    chocolateBreak.addEventListener('click', revealChocolateWebsite);
    chocolateIntroSkip.addEventListener('click', function () {
      finishChocolateIntro(false);
    });
    chocolateIntro.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        finishChocolateIntro();
      } else if (document.activeElement === chocolateBreak &&
                 ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].indexOf(event.key) !== -1) {
        event.preventDefault();
        if (event.key === 'ArrowUp') rotationX -= 12;
        if (event.key === 'ArrowDown') rotationX += 12;
        if (event.key === 'ArrowLeft') rotationY -= 12;
        if (event.key === 'ArrowRight') rotationY += 12;
        chocolateBreak.style.setProperty('--chocolate-rotate-x', rotationX + 'deg');
        chocolateBreak.style.setProperty('--chocolate-rotate-y', rotationY + 'deg');
      } else if (event.key === 'Tab') {
        if (event.shiftKey && document.activeElement === chocolateBreak) {
          event.preventDefault();
          chocolateIntroSkip.focus();
        } else if (!event.shiftKey && document.activeElement === chocolateIntroSkip) {
          event.preventDefault();
          chocolateBreak.focus();
        }
      }
    });
  }

  function num(t) {
    return parseInt(t.replace(/[^0-9]/g, ''), 10);
  }

  function toast(t) {
    var e = $('toast');
    e.textContent = t;
    e.classList.add('on');
    setTimeout(function () {
      e.classList.remove('on');
    }, 1400);
  }

  $('upi-disp').textContent = UPI_ID;
  $('cp-upi').addEventListener('click', function () {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(UPI_ID);
    }
    toast('UPI ID copied!');
  });

  document.querySelectorAll('input[name=pay]').forEach(function (r) {
    r.addEventListener('change', function () {
      $('upi-box').style.display = this.value.indexOf('Google Pay') === 0 ? 'block' : 'none';
    });
  });

  function add(name, price) {
    var f = cart.filter(function (c) {
      return c.name === name;
    })[0];
    if (f) {
      f.q++;
    } else {
      cart.push({ name: name, price: price, q: 1 });
    }
    render();
    toast('Added: ' + name);
    var b = $('fab');
    b.classList.remove('hop');
    void b.offsetWidth;
    b.classList.add('hop');
  }

  function render() {
    var t = 0,
        n = 0,
        h = '';
    cart.forEach(function (c, i) {
      t += c.price * c.q;
      n += c.q;
      h += '<div class="ci"><span>' + c.name + '</span>' +
           '<button class="q" data-i="' + i + '" data-d="-1">−</button>' +
           '<b>' + c.q + '</b>' +
           '<button class="q" data-i="' + i + '" data-d="1">+</button>' +
           '<b style="min-width:64px;text-align:right">₹' + (c.price * c.q) + '</b></div>';
    });

    $('cl').innerHTML = h;
    $('cn').textContent = n;
    $('ct').textContent = '₹' + t;
    $('tt').textContent = '₹' + t;
    $('fab').classList.toggle('on', n > 0);
    $('fab').setAttribute('aria-label', n
      ? 'Open shopping cart, ' + n + (n === 1 ? ' item' : ' items') + ', total ₹' + t
      : 'Open shopping cart, cart is empty');
    $('ck').style.display = n ? 'block' : 'none';
    $('ef').style.display = n ? 'none' : 'block';

    if (UPI_ID && n) {
      var upiUrl = 'upi://pay?pa=' + UPI_ID +
                   '&pn=' + encodeURIComponent(UPI_NAME) +
                   '&am=' + t +
                   '&cu=INR' +
                   '&tn=' + encodeURIComponent('Lolas Tasty Bites Order');
      $('qr-amt').textContent = '₹' + t;
      $('upb').textContent = 'Pay ₹' + t + ' via UPI App';
      $('upb').href = upiUrl;
      $('uqr').src = 'https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=' + encodeURIComponent(upiUrl);
    }

    if (!n) {
      $('ov').classList.remove('on');
    }
  }

  $('cl').addEventListener('click', function (e) {
    var b = e.target.closest('.q');
    if (!b) return;
    var c = cart[+b.getAttribute('data-i')];
    c.q += +b.getAttribute('data-d');
    if (c.q < 1) {
      cart.splice(+b.getAttribute('data-i'), 1);
    }
    render();
  });

  document.querySelectorAll('.panel').forEach(function (p) {
    var isW = p.id === 'p3',
        suf = p.id === 'p1' ? ' (per piece)' : '',
        pre = p.id === 'p2' ? 'Bar – ' : '';

    p.querySelectorAll('.row').forEach(function (r) {
      var s = r.children;
      if (r.classList.contains('h')) {
        r.appendChild(document.createElement('span'));
        return;
      }
      var name = s[0].textContent;
      if (isW) {
        [[1, ' (½ kg)'], [2, ' (1 kg)']].forEach(function (x) {
          var el = s[x[0]];
          el.classList.add('pbtn');
          el.title = 'Add to cart';
          el.addEventListener('click', function () {
            add(name + x[1], num(el.textContent));
          });
        });
        r.appendChild(document.createElement('span'));
      } else {
        var b = s[2],
            btn = document.createElement('button');
        btn.className = 'addb';
        btn.textContent = '+ Add';
        btn.addEventListener('click', function () {
          var w = s[1].textContent;
          add(pre + name + (w ? ' (' + w + ')' : '') + suf, num(b.textContent));
        });
        r.appendChild(btn);
      }
    });
  });

  document.querySelectorAll('[data-cart-item]').forEach(function (button) {
    button.addEventListener('click', function () {
      add(button.getAttribute('data-cart-item'), num(button.getAttribute('data-cart-price')));
    });
  });

  var surpriseButton = $('surprise-me');
  if (surpriseButton) {
    surpriseButton.addEventListener('click', function () {
      var options = document.querySelectorAll('.product-add[data-cart-item]'),
          surpriseNote = $('surprise-note');
      if (!options.length) {
        surpriseNote.textContent = 'No chocolates are available to add right now.';
        return;
      }
      var selected = options[Math.floor(Math.random() * options.length)];
      surpriseNote.textContent = 'Added a surprise: ' + selected.getAttribute('data-cart-item') + '.';
      selected.click();
    });
  }

  $('fab').addEventListener('click', function () { $('ov').classList.add('on'); });
  $('cx').addEventListener('click', function () { $('ov').classList.remove('on'); });
  $('ov').addEventListener('click', function (e) {
    if (e.target === $('ov')) $('ov').classList.remove('on');
  });

  $('fm').addEventListener('change', function () {
    $('fw').style.display = this.value === 'Delivery' ? 'block' : 'none';
  });

  $('sb').addEventListener('click', async function () {
    var n = $('fn').value.trim(),
        ph = $('fp').value.trim(),
        m = $('fm').value,
        ad = $('fa').value.trim(),
        nt = $('fo').value.trim(),
        utr = $('utr').value.trim(),
        er = $('er'),
        submitButton = $('sb');
    var pay = document.querySelector('input[name=pay]:checked').value;

    if (!cart.length) return;
    if (!n || !ph) {
      er.textContent = 'Please enter your name and phone number.';
      return;
    }
    if (m === 'Delivery' && !ad) {
      er.textContent = 'Please enter your delivery address.';
      return;
    }
    if (pay.indexOf('Google Pay') === 0 && !utr) {
      er.textContent = 'Please complete the Google Pay / UPI payment and enter your 12-digit Transaction ID / UTR.';
      return;
    }

    er.textContent = '';
    submitButton.disabled = true;
    submitButton.textContent = 'Saving order...';
    var t = 0,
        l = cart.map(function (c) {
          t += c.price * c.q;
          return '• ' + c.name + ' × ' + c.q + ' = ₹' + (c.price * c.q);
        });

    var payload = {
      name: n,
      phone: ph,
      delivery_mode: m,
      address: m === 'Delivery' ? ad : '',
      note: nt,
      payment: pay,
      utr: utr,
      total: t,
      items: cart.map(function (c) {
        return { name: c.name, qty: c.q, price: c.price };
      })
    };

    try {
      var response = await fetch('/api/orders', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(payload)
      });

      var result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || 'Unable to save order.');
      }
      console.log('Order saved to backend:', result);
    } catch (err) {
      console.error('Backend save failed:', err);
      er.textContent = 'Order could not be saved online. Please try again or contact support.';
      submitButton.disabled = false;
      submitButton.textContent = 'Place order on WhatsApp';
      return;
    }

    var msg = 'Hello Lolas_tasty_bites! I would like to place an order:\n\n' +
              l.join('\n') +
              '\n\nTotal: ₹' + t +
              '\nOrder ID: ' + result.order_id +
              '\nName: ' + n +
              '\nPhone: ' + ph +
              '\n' + m + (m === 'Delivery' ? ' address: ' + ad : '') +
              '\nPayment: ' + pay +
              (pay.indexOf('Google Pay') === 0 && utr ? '\nUPI payment reference / UTR: ' + utr : '') +
              (nt ? '\nNote: ' + nt : '');

    var url = 'https://wa.me/' + PHONE + '?text=' + encodeURIComponent(msg);
    er.textContent = 'Order saved. Opening WhatsApp...';
    window.location.assign(url);
  });

  var tabs = document.querySelectorAll('.tab');
  tabs.forEach(function (t) {
    t.addEventListener('click', function () {
      tabs.forEach(function (x) {
        x.classList.remove('on');
        x.setAttribute('aria-selected', 'false');
      });
      document.querySelectorAll('.panel').forEach(function (p) { p.classList.remove('on'); });
      t.classList.add('on');
      t.setAttribute('aria-selected', 'true');
      document.getElementById(t.getAttribute('data-p')).classList.add('on');
    });
  });

  var reviewForm = $('review-form');
  if (reviewForm) {
    var reviewList = $('review-list'),
        reviewSummary = $('review-summary'),
        reviewStatus = $('review-status'),
        reviewSubmit = $('review-submit');

    function updateReviewSummary(summary) {
      var count = Number(summary.count);
      reviewSummary.textContent = count
        ? Number(summary.average_rating).toFixed(1) + ' out of 5 · ' + count + (count === 1 ? ' review' : ' reviews')
        : 'No reviews yet';
    }

    function createReviewCard(review) {
      var card = document.createElement('article'),
          stars = document.createElement('p'),
          quote = document.createElement('p'),
          author = document.createElement('p');
      card.className = 'review-card';
      stars.className = 'review-stars';
      stars.setAttribute('role', 'img');
      stars.setAttribute('aria-label', review.rating + ' out of 5 stars');
      stars.textContent = '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating);
      quote.className = 'review-quote';
      quote.textContent = review.review;
      author.className = 'review-author';
      author.textContent = review.name;
      card.appendChild(stars);
      card.appendChild(quote);
      card.appendChild(author);
      return card;
    }

    async function loadReviews() {
      try {
        var response = await fetch('/api/reviews');
        var result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || 'Unable to load reviews.');
        }
        reviewList.replaceChildren();
        if (!result.reviews.length) {
          var empty = document.createElement('p');
          empty.className = 'review-empty';
          empty.textContent = 'No reviews yet. Be the first to share your experience.';
          reviewList.appendChild(empty);
        } else {
          result.reviews.forEach(function (review) {
            reviewList.appendChild(createReviewCard(review));
          });
        }
        updateReviewSummary(result);
      } catch (error) {
        console.error('Reviews could not be loaded:', error);
        reviewList.textContent = 'Reviews could not be loaded right now. Please try again later.';
        reviewSummary.textContent = 'Reviews temporarily unavailable';
      }
    }

    reviewForm.addEventListener('submit', async function (event) {
      event.preventDefault();
      reviewStatus.textContent = '';
      reviewSubmit.disabled = true;
      reviewSubmit.textContent = 'Publishing...';

      try {
        var response = await fetch('/api/reviews', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            name: $('review-name').value.trim(),
            rating: Number(reviewForm.elements.rating.value),
            review: $('review-text').value.trim()
          })
        });
        var result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || 'Unable to publish your review.');
        }

        var empty = reviewList.querySelector('.review-empty');
        if (empty) empty.remove();
        reviewList.prepend(createReviewCard(result.review));
        while (reviewList.children.length > 6) {
          reviewList.lastElementChild.remove();
        }
        updateReviewSummary(result.summary);
        reviewForm.reset();
        reviewStatus.textContent = 'Thank you! Your review is now published.';
      } catch (error) {
        console.error('Review submission failed:', error);
        reviewStatus.textContent = error.message || 'Your review could not be submitted. Please try again.';
      } finally {
        reviewSubmit.disabled = false;
        reviewSubmit.textContent = 'Publish review';
      }
    });

    loadReviews();
  }

  var els = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add('show');
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.15 });
    els.forEach(function (el, k) {
      el.style.transitionDelay = ((k % 3) * 0.12) + 's';
      io.observe(el);
    });
  } else {
    els.forEach(function (el) { el.classList.add('show'); });
  }
})();
