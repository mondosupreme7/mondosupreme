(function () {
  var KEY = 'mondosupreme.quote_idx.v1';
  var RECENT_KEY = 'mondosupreme.quote_recent.v1';
  var HISTORY = 8;
  var memoryHist = [];
  var histReady = false;
  var legacyIndex = NaN;
  var CURATED = [
    { text: 'The best way out is always through.', author: 'Robert Frost' },
    { text: 'Well done is better than well said.', author: 'Benjamin Franklin' },
    { text: 'Do what you can, with what you have, where you are.', author: 'Theodore Roosevelt' },
    { text: 'Genius is one percent inspiration and ninety-nine percent perspiration.', author: 'Thomas Edison' },
    { text: 'The journey of a thousand miles begins with a single step.', author: 'Lao Tzu' },
    { text: 'What you are stands over you the while, and thunders so that I cannot hear what you say to the contrary.', author: 'Ralph Waldo Emerson' },
    { text: 'Start where you are. Use what you have. Do what you can.', author: 'Arthur Ashe' },
    { text: 'You must do the thing you think you cannot do.', author: 'Eleanor Roosevelt' },
    { text: 'I learned that courage was not the absence of fear, but the triumph over it.', author: 'Nelson Mandela' },
    { text: 'Education is the most powerful weapon which you can use to change the world.', author: 'Nelson Mandela' },
    { text: 'We are all in the gutter, but some of us are looking at the stars.', author: 'Oscar Wilde' },
    { text: 'We are what we repeatedly do. Excellence, then, is not an act, but a habit.', author: 'Will Durant' },
    { text: 'Courage is resistance to fear, mastery of fear, not absence of fear.', author: 'Mark Twain' },
    { text: 'If you tell the truth, you don\'t have to remember anything.', author: 'Mark Twain' },
    { text: 'The only limit to our realization of tomorrow will be our doubts of today.', author: 'Franklin D. Roosevelt' },
    { text: 'The only thing we have to fear is fear itself.', author: 'Franklin D. Roosevelt' },
    { text: 'Injustice anywhere is a threat to justice everywhere.', author: 'Martin Luther King Jr.' },
    { text: 'Darkness cannot drive out darkness; only light can do that. Hate cannot drive out hate; only love can do that.', author: 'Martin Luther King Jr.' },
    { text: 'The time is always right to do what is right.', author: 'Martin Luther King Jr.' },
    { text: 'I am the master of my fate: I am the captain of my soul.', author: 'William Ernest Henley' },
    { text: 'Two roads diverged in a wood, and I—I took the one less traveled by.', author: 'Robert Frost' },
    { text: 'The woods are lovely, dark and deep, but I have promises to keep, and miles to go before I sleep.', author: 'Robert Frost' },
    { text: 'Tell me, what is it you plan to do with your one wild and precious life?', author: 'Mary Oliver' },
    { text: 'Hope is the thing with feathers that perches in the soul.', author: 'Emily Dickinson' },
    { text: 'I dwell in Possibility.', author: 'Emily Dickinson' },
    { text: 'Not all those who wander are lost.', author: 'J. R. R. Tolkien' },
    { text: 'The only way to do great work is to love what you do.', author: 'Steve Jobs' },
    { text: 'Stay hungry. Stay foolish.', author: 'Stewart Brand' },
    { text: 'That\'s one small step for a man, one giant leap for mankind.', author: 'Neil Armstrong' },
    { text: 'The important thing is not to stop questioning.', author: 'Albert Einstein' },
    { text: 'Ask not what your country can do for you—ask what you can do for your country.', author: 'John F. Kennedy' },
    { text: 'I think, therefore I am.', author: 'René Descartes' },
    { text: 'This above all: to thine own self be true.', author: 'William Shakespeare' },
    { text: 'The fault, dear Brutus, is not in our stars, but in ourselves.', author: 'William Shakespeare' },
    { text: 'We few, we happy few, we band of brothers.', author: 'William Shakespeare' },
    { text: 'Brevity is the soul of wit.', author: 'William Shakespeare' },
    { text: 'What does not kill me makes me stronger.', author: 'Friedrich Nietzsche' },
    { text: 'I have nothing to offer but blood, toil, tears and sweat.', author: 'Winston Churchill' },
    { text: 'If I have seen further it is by standing on the shoulders of giants.', author: 'Isaac Newton' },
    { text: 'The mass of men lead lives of quiet desperation.', author: 'Henry David Thoreau' },
    { text: 'Our life is frittered away by detail. Simplify, simplify.', author: 'Henry David Thoreau' },
    { text: 'I am no bird; and no net ensnares me.', author: 'Charlotte Brontë' },
    { text: 'It is a truth universally acknowledged, that a single man in possession of a good fortune, must be in want of a wife.', author: 'Jane Austen' },
    { text: 'So we beat on, boats against the current, borne back ceaselessly into the past.', author: 'F. Scott Fitzgerald' },
    { text: 'All animals are equal, but some animals are more equal than others.', author: 'George Orwell' },
    { text: 'It was the best of times, it was the worst of times.', author: 'Charles Dickens' },
    { text: 'I am large, I contain multitudes.', author: 'Walt Whitman' },
    { text: 'Do I dare disturb the universe?', author: 'T. S. Eliot' },
    { text: 'Do not go gentle into that good night.', author: 'Dylan Thomas' },
    { text: 'If you can keep your head when all about you are losing theirs.', author: 'Rudyard Kipling' },
    { text: 'How wonderful it is that nobody need wait a single moment before starting to improve the world.', author: 'Anne Frank' },
    { text: 'I am not afraid of storms, for I am learning how to sail my ship.', author: 'Louisa May Alcott' },
    { text: 'The world breaks everyone and afterward many are strong at the broken places.', author: 'Ernest Hemingway' },
    { text: 'There is no greater agony than bearing an untold story inside you.', author: 'Maya Angelou' },
    { text: 'You may shoot me with your words, you may cut me with your eyes, you may kill me with your hatefulness, but still, like air, I\'ll rise.', author: 'Maya Angelou' },
    { text: 'Ships at a distance have every man\'s wish on board.', author: 'Zora Neale Hurston' },
    { text: 'Freeing yourself was one thing, claiming ownership of that freed self was another.', author: 'Toni Morrison' },
    { text: 'We accept the love we think we deserve.', author: 'Stephen Chbosky' },
    { text: 'It is only with the heart that one can see rightly; what is essential is invisible to the eye.', author: 'Antoine de Saint-Exupéry' },
    { text: 'It\'s no use going back to yesterday, because I was a different person then.', author: 'Lewis Carroll' },
    { text: 'Why, sometimes I\'ve believed as many as six impossible things before breakfast.', author: 'Lewis Carroll' },
    { text: 'You have brains in your head. You have feet in your shoes.', author: 'Dr. Seuss' },
    { text: 'Unless someone like you cares a whole awful lot, nothing is going to get better. It\'s not.', author: 'Dr. Seuss' },
    { text: 'I have always depended on the kindness of strangers.', author: 'Tennessee Williams' },
    { text: 'After all, tomorrow is another day.', author: 'Margaret Mitchell' },
    { text: 'The unexamined life is not worth living.', author: 'Socrates' },
    { text: 'Float like a butterfly, sting like a bee.', author: 'Muhammad Ali' },
    { text: 'If you want to go fast, go alone. If you want to go far, go together.', author: 'Unknown' },
    { text: 'Fall seven times and stand up eight.', author: 'Unknown' },
    { text: 'Nothing in life is to be feared, it is only to be understood.', author: 'Marie Curie' },
    { text: 'The Analytical Engine weaves algebraic patterns just as the Jacquard loom weaves flowers and leaves.', author: 'Ada Lovelace' },
    { text: 'The most dangerous phrase in the language is, "We\'ve always done it this way."', author: 'Grace Hopper' },
    { text: 'Never be limited by other people\'s limited imaginations.', author: 'Mae Jemison' },
    { text: 'One child, one teacher, one book, and one pen can change the world.', author: 'Malala Yousafzai' },
    { text: 'It\'s the little things citizens do. That\'s what will make the difference.', author: 'Wangari Maathai' },
    { text: 'Your silence will not protect you.', author: 'Audre Lorde' },
    { text: 'Love is an action, never simply a feeling.', author: 'bell hooks' },
    { text: 'All that you touch, you change. All that you change changes you.', author: 'Octavia E. Butler' },
    { text: 'Not everything that is faced can be changed, but nothing can be changed until it is faced.', author: 'James Baldwin' },
    { text: 'Nobody\'s free until everybody\'s free.', author: 'Fannie Lou Hamer' },
    { text: 'If they don\'t give you a seat at the table, bring a folding chair.', author: 'Shirley Chisholm' },
    { text: 'The way to right wrongs is to turn the light of truth upon them.', author: 'Ida B. Wells' },
    { text: 'When and where I enter, the whole race enters with me.', author: 'Anna Julia Cooper' },
    { text: 'If there is no struggle, there is no progress.', author: 'Frederick Douglass' },
    { text: 'Hope is a song in a weary throat.', author: 'Pauli Murray' },
    { text: 'Never, ever be afraid to make some noise and get in good trouble, necessary trouble.', author: 'John Lewis' },
    { text: 'A nation is formed by the willingness of each of us to share in the responsibility for upholding the common good.', author: 'Barbara Jordan' },
    { text: 'We are each other\'s harvest; we are each other\'s business; we are each other\'s magnitude and bond.', author: 'Gwendolyn Brooks' },
    { text: 'Come celebrate with me that every day something has tried to kill me and has failed.', author: 'Lucille Clifton' },
    { text: 'Remember the sky that you were born under.', author: 'Joy Harjo' },
    { text: 'You only have to let the soft animal of your body love what it loves.', author: 'Mary Oliver' },
    { text: 'Research is formalized curiosity. It is poking and prying with a purpose.', author: 'Zora Neale Hurston' },
    { text: 'The role of the artist is to make the revolution irresistible.', author: 'Toni Cade Bambara' },
    { text: 'For there is always light, if only we\'re brave enough to see it. If only we\'re brave enough to be it.', author: 'Amanda Gorman' },
    { text: 'Hold fast to dreams, for if dreams die, life is a broken-winged bird that cannot fly.', author: 'Langston Hughes' },
    { text: 'I know why the caged bird sings.', author: 'Paul Laurence Dunbar' },
    { text: 'Imagination! who can sing thy force?', author: 'Phillis Wheatley' },
    { text: 'No race can prosper till it learns that there is as much dignity in tilling a field as in writing a poem.', author: 'Booker T. Washington' },
    { text: 'The cost of liberty is less than the price of repression.', author: 'W. E. B. Du Bois' },
    { text: 'It is our duty to fight for our freedom. It is our duty to win.', author: 'Assata Shakur' },
    { text: 'When they go low, we go high.', author: 'Michelle Obama' },
    { text: 'I would like to be remembered as a person who wanted to be free.', author: 'Rosa Parks' },
    { text: 'If there is a book that you want to read, but it hasn\'t been written yet, then you must write it.', author: 'Toni Morrison' },
    { text: 'What you do not want done to yourself, do not do to others.', author: 'Confucius' },
    { text: 'If you know the enemy and know yourself, you need not fear the result of a hundred battles.', author: 'Sun Tzu' },
    { text: 'In spring, it is the dawn.', author: 'Sei Shōnagon' },
    { text: 'The old pond—a frog jumps in, the sound of water.', author: 'Matsuo Bashō' },
    { text: 'In this world we walk on the roof of hell, gazing at flowers.', author: 'Kobayashi Issa' },
    { text: 'Don\'t tell me women are not the stuff of heroes.', author: 'Qiu Jin' },
    { text: 'To study the Way is to study the self.', author: 'Dōgen' },
    { text: 'Faith is the bird that feels the light and sings when the dawn is still dark.', author: 'Rabindranath Tagore' },
    { text: 'I measure the progress of a community by the degree of progress which women have achieved.', author: 'B. R. Ambedkar' },
    { text: 'It is not power that corrupts but fear.', author: 'Aung San Suu Kyi' },
    { text: 'Another world is not only possible, she is on her way.', author: 'Arundhati Roy' },
    { text: 'The single story creates stereotypes, and the problem with stereotypes is not that they are untrue, but that they are incomplete.', author: 'Chimamanda Ngozi Adichie' },
    { text: 'Hatred does not cease by hatred, but only by love; this is the eternal rule.', author: 'The Buddha' },
    { text: 'Walk as if you are kissing the Earth with your feet.', author: 'Thich Nhat Hanh' },
    { text: 'Be kind whenever possible. It is always possible.', author: 'Dalai Lama' },
    { text: 'Do your little bit of good where you are; it\'s those little bits of good put together that overwhelm the world.', author: 'Desmond Tutu' },
    { text: 'The most potent weapon in the hands of the oppressor is the mind of the oppressed.', author: 'Steve Biko' },
    { text: 'The world has no end, and what is good among one people is an abomination with others.', author: 'Chinua Achebe' },
    { text: 'No one leaves home unless home is the mouth of a shark.', author: 'Warsan Shire' },
    { text: 'We have on this earth what makes life worth living.', author: 'Mahmoud Darwish' },
    { text: 'Work is love made visible.', author: 'Kahlil Gibran' },
    { text: 'I don\'t study to know more, but to ignore less.', author: 'Sor Juana Inés de la Cruz' },
    { text: 'Many things we need can wait. The child cannot.', author: 'Gabriela Mistral' },
    { text: 'Freedom is not enough. What I desire doesn\'t have a name yet.', author: 'Clarice Lispector' },
    { text: 'Life is not what one lived, but what one remembers and how one remembers it in order to recount it.', author: 'Gabriel García Márquez' },
    { text: 'I have always imagined that Paradise will be a kind of library.', author: 'Jorge Luis Borges' },
    { text: 'Solitude is the profoundest fact of the human condition.', author: 'Octavio Paz' },
    { text: 'I want to do with you what spring does with the cherry trees.', author: 'Pablo Neruda' },
    { text: 'Let us wake up! Let us wake up, humankind! We\'re out of time.', author: 'Berta Cáceres' },
    { text: 'I never paint dreams or nightmares. I paint my own reality.', author: 'Frida Kahlo' },
    { text: 'Polka dots are a way to infinity.', author: 'Yayoi Kusama' },
    { text: 'Art is a guarantee of sanity.', author: 'Louise Bourgeois' },
    { text: 'Art is the concrete representation of our most subtle feelings.', author: 'Agnes Martin' },
    { text: 'To see takes time, like to have a friend takes time.', author: 'Georgia O\'Keeffe' },
    { text: 'There are 360 degrees, so why stick to one?', author: 'Zaha Hadid' },
    { text: 'The only real stumbling block is fear of failure. In cooking you\'ve got to have a what-the-hell attitude.', author: 'Julia Child' },
    { text: 'First we eat, then we do everything else.', author: 'M. F. K. Fisher' },
    { text: 'Have nothing in your houses that you do not know to be useful or believe to be beautiful.', author: 'William Morris' },
    { text: 'Do nothing which is of no use.', author: 'Miyamoto Musashi' },
    { text: 'Ever tried. Ever failed. No matter. Try again. Fail again. Fail better.', author: 'Samuel Beckett' },
    { text: 'We suffer more often in imagination than in reality.', author: 'Seneca' },
    { text: 'Men are disturbed not by things, but by the views which they take of them.', author: 'Epictetus' },
    { text: 'You have power over your mind, not outside events. Realize this, and you will find strength.', author: 'Marcus Aurelius' },
    { text: 'No man ever steps in the same river twice.', author: 'Heraclitus' },
    { text: 'We become just by doing just acts.', author: 'Aristotle' },
    { text: 'The beginning is the most important part of the work.', author: 'Plato' },
    { text: 'Someone, I tell you, will remember us.', author: 'Sappho' },
    { text: 'I can resist everything except temptation.', author: 'Oscar Wilde' },
    { text: 'You can lead a horticulture, but you can\'t make her think.', author: 'Dorothy Parker' },
    { text: 'When I\'m good, I\'m very good, but when I\'m bad, I\'m better.', author: 'Mae West' },
    { text: 'I refuse to join any club that would have me as a member.', author: 'Groucho Marx' },
    { text: 'Even if you\'re on the right track, you\'ll get run over if you just sit there.', author: 'Will Rogers' },
    { text: 'Above all, be the heroine of your life, not the victim.', author: 'Nora Ephron' },
    { text: 'Worry is like a rocking chair: it gives you something to do but never gets you anywhere.', author: 'Erma Bombeck' },
    { text: 'The mountains are calling and I must go.', author: 'John Muir' },
    { text: 'In nature nothing exists alone.', author: 'Rachel Carson' },
    { text: 'All flourishing is mutual.', author: 'Robin Wall Kimmerer' },
    { text: 'A thing is right when it tends to preserve the integrity, stability, and beauty of the biotic community.', author: 'Aldo Leopold' },
    { text: 'What you do makes a difference, and you have to decide what kind of difference you want to make.', author: 'Jane Goodall' },
    { text: 'No water, no life. No blue, no green.', author: 'Sylvia Earle' },
    { text: 'It\'s a grand thing, to get leave to live.', author: 'Nan Shepherd' },
    { text: 'How we spend our days is, of course, how we spend our lives.', author: 'Annie Dillard' },
    { text: 'The Earth is what we all have in common.', author: 'Wendell Berry' },
    { text: 'The eyes of the future are looking back at us and they are praying for us to see beyond our own time.', author: 'Terry Tempest Williams' },
    { text: 'Nature holds the key to our aesthetic, intellectual, cognitive and even spiritual satisfaction.', author: 'E. O. Wilson' },
    { text: 'We are made of star-stuff.', author: 'Carl Sagan' },
    { text: 'The first principle is that you must not fool yourself—and you are the easiest person to fool.', author: 'Richard Feynman' },
    { text: 'Imagination is more important than knowledge.', author: 'Albert Einstein' },
    { text: 'Ignorance more frequently begets confidence than does knowledge.', author: 'Charles Darwin' },
    { text: 'Nothing is too wonderful to be true, if it be consistent with the laws of nature.', author: 'Michael Faraday' },
    { text: 'Life is either a daring adventure or nothing.', author: 'Helen Keller' },
    { text: 'One is not born, but rather becomes, a woman.', author: 'Simone de Beauvoir' },
    { text: 'Attention is the rarest and purest form of generosity.', author: 'Simone Weil' },
    { text: 'Love doesn\'t just sit there, like a stone; it has to be made, like bread, remade all the time, made new.', author: 'Ursula K. Le Guin' },
    { text: 'Look for the helpers.', author: 'Fred Rogers' },
    { text: 'With malice toward none, with charity for all.', author: 'Abraham Lincoln' },
  ];
  var textEl = document.getElementById('quoteText');
  var byEl = document.getElementById('quoteBy');
  var nextBtn = document.getElementById('quoteNext');
  var kicker = document.getElementById('quoteMeta');
  var form = document.getElementById('quoteOwner');
  var statusEl = document.getElementById('quoteStatus');
  var customList = document.getElementById('quoteCustom');
  if (!textEl || !nextBtn) return;

  var custom = [];
  var current = null;
  var committed = false;
  var owner = false;

  function displayAuthor(author) {
    var text = String(author == null ? '' : author).replace(/^[\s\u2014\u2013\-]+/, '').trim();
    if (!text) return '';
    var name = text.replace(/[,.].*$/, '').trim();
    if (/^mondo\s*supreme$/i.test(name)) return 'Unknown';
    return text;
  }
  function quoteKey(quote) {
    return JSON.stringify([String(quote.text), String(quote.author)]);
  }
  function storageGet(store, key) {
    try {
      if (!store) return null;
      return store.getItem(key);
    } catch (e) {
      return null;
    }
  }
  function absorb(raw) {
    if (raw == null || raw === '') return;
    if (raw.charAt(0) === '[') {
      try {
        var parsed = JSON.parse(raw);
        if (!Array.isArray(parsed)) return;
        parsed.forEach(function (key) {
          if (typeof key === 'string' && memoryHist.indexOf(key) === -1) memoryHist.push(key);
        });
      } catch (e) {}
      return;
    }
    var n = parseInt(raw, 10);
    if (isFinite(n)) legacyIndex = Math.floor(n);
  }
  function loadHist() {
    if (histReady) return memoryHist;
    histReady = true;
    memoryHist = [];
    legacyIndex = NaN;
    absorb(storageGet(typeof localStorage === 'undefined' ? null : localStorage, KEY));
    absorb(storageGet(typeof sessionStorage === 'undefined' ? null : sessionStorage, RECENT_KEY));
    if (memoryHist.length > HISTORY) memoryHist = memoryHist.slice(-HISTORY);
    return memoryHist;
  }
  function writeHist() {
    memoryHist = memoryHist.slice(-HISTORY);
    var payload = JSON.stringify(memoryHist);
    try { localStorage.setItem(KEY, payload); } catch (e) {}
    try { sessionStorage.setItem(RECENT_KEY, payload); } catch (e) {}
  }
  function remember(quote) {
    var key = quoteKey(quote);
    loadHist();
    memoryHist = memoryHist.filter(function (item) { return item !== key; });
    memoryHist.push(key);
    writeHist();
  }
  function seedLegacy(list) {
    loadHist();
    if (!isFinite(legacyIndex)) return;
    if (legacyIndex < 0 || legacyIndex >= list.length) return;
    var key = quoteKey(list[legacyIndex]);
    legacyIndex = NaN;
    if (memoryHist.indexOf(key) === -1) {
      memoryHist.push(key);
      writeHist();
    }
  }
  function pool() {
    var list = CURATED.map(function (quote) {
      return { text: quote.text, author: quote.author, pinned: false, id: '' };
    });
    custom.forEach(function (quote) {
      var match = null;
      for (var i = 0; i < list.length; i++) {
        if (list[i].text === quote.text && list[i].author === quote.author) {
          match = list[i];
          break;
        }
      }
      if (match) {
        match.pinned = !!(quote.pinned || match.pinned);
        if (quote.id) match.id = quote.id;
      } else {
        list.push(quote);
      }
    });
    return list;
  }
  function pick(list, recent) {
    var n = list.length;
    if (n <= 1) return 0;
    var banned = {};
    var i;
    for (i = 0; i < recent.length; i++) banned[recent[i]] = true;
    var candidates = [];
    for (i = 0; i < n; i++) {
      if (!banned[quoteKey(list[i])]) candidates.push(i);
    }
    if (!candidates.length) {
      var last = recent.length ? recent[recent.length - 1] : '';
      for (i = 0; i < n; i++) {
        if (quoteKey(list[i]) !== last) candidates.push(i);
      }
    }
    if (!candidates.length) return 0;
    return candidates[Math.floor(Math.random() * candidates.length)];
  }
  function paint(quote, index, total) {
    current = quote;
    textEl.textContent = quote.text;
    byEl.textContent = '';
    var shown = displayAuthor(quote.author);
    if (shown) byEl.appendChild(document.createTextNode('— ' + shown));
    if (quote.pinned) {
      var flag = document.createElement('span');
      flag.className = 'quote-flag';
      flag.textContent = 'PINNED';
      byEl.appendChild(flag);
    }
    if (kicker) kicker.textContent = (index + 1) + ' of ' + total;
  }
  function present() {
    var list = pool();
    if (!list.length) return;
    seedLegacy(list);
    var recent = loadHist().slice();
    if (current) {
      var shown = quoteKey(current);
      if (recent.indexOf(shown) === -1) recent.push(shown);
    }
    var index = pick(list, recent);
    if (current && list.length > 1 && list[index].text === current.text && list[index].author === current.author) {
      var j;
      for (j = 0; j < list.length; j++) {
        if (list[j].text !== current.text || list[j].author !== current.author) {
          index = j;
          break;
        }
      }
    }
    remember(list[index]);
    paint(list[index], index, list.length);
  }
  function preview() {
    if (current) return;
    present();
  }
  function commit() {
    if (committed) return;
    committed = true;
    if (current) {
      remember(current);
      refreshSame();
      return;
    }
    present();
  }
  function showNext() {
    if (!committed) commit();
    if (pool().length < 2) return;
    present();
  }
  function refreshSame() {
    if (!current) return;
    var list = pool();
    var index = -1;
    var i;
    for (i = 0; i < list.length; i++) {
      if (list[i].text === current.text && list[i].author === current.author) {
        index = i;
        break;
      }
    }
    if (index < 0) return;
    paint(list[index], index, list.length);
  }
  function setStatus(message) {
    if (statusEl) statusEl.textContent = message;
  }
  function renderCustom() {
    if (!customList) return;
    customList.textContent = '';
    custom.forEach(function (quote) {
      var li = document.createElement('li');
      var label = document.createElement('span');
      label.className = 'quote-custom-text';
      label.textContent = (quote.pinned ? '[pinned] ' : '') + quote.text + (displayAuthor(quote.author) ? ' — ' + displayAuthor(quote.author) : '');
      var pinBtn = document.createElement('button');
      pinBtn.type = 'button';
      pinBtn.className = 'btn';
      pinBtn.textContent = quote.pinned ? 'Unpin' : 'Pin';
      pinBtn.addEventListener('click', function () {
        savePin(quote.id, !quote.pinned);
      });
      var removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.className = 'btn';
      removeBtn.textContent = 'Remove';
      removeBtn.addEventListener('click', function () {
        removeQuote(quote.id);
      });
      li.appendChild(label);
      li.appendChild(pinBtn);
      li.appendChild(removeBtn);
      customList.appendChild(li);
    });
  }
  function applyCustom(snap) {
    var next = [];
    snap.forEach(function (child) {
      var value = child.val() || {};
      if (typeof value.text !== 'string' || typeof value.author !== 'string') return;
      next.push({
        id: child.key,
        text: value.text,
        author: value.author,
        pinned: value.pinned === true,
        createdAt: typeof value.createdAt === 'number' ? value.createdAt : 0
      });
    });
    next.sort(function (a, b) {
      if (a.createdAt !== b.createdAt) return a.createdAt - b.createdAt;
      return a.id < b.id ? -1 : 1;
    });
    custom = next;
    renderCustom();
    try { sessionStorage.setItem('mondosupreme.quotes.cache.v1', JSON.stringify(custom)); } catch (e) {}
    if (!committed) commit();
    else refreshSame();
  }
  function readCache() {
    try {
      var raw = sessionStorage.getItem('mondosupreme.quotes.cache.v1');
      if (raw == null) return false;
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return false;
      custom = parsed.filter(function (quote) {
        return quote && typeof quote.text === 'string' && typeof quote.author === 'string';
      }).map(function (quote) {
        return {
          id: typeof quote.id === 'string' ? quote.id : '',
          text: quote.text,
          author: quote.author,
          pinned: quote.pinned === true,
          createdAt: typeof quote.createdAt === 'number' ? quote.createdAt : 0
        };
      });
      return true;
    } catch (e) {
      return false;
    }
  }
  function db() {
    if (typeof firebase === 'undefined' || !window.MONDO_BOARD_CONFIG || !window.MONDO_BOARD_CONFIG.apiKey) return null;
    try {
      if (!firebase.apps.length) {
        if (!firebase.initializeApp._mondoAppCheck) return null;
        firebase.initializeApp(window.MONDO_BOARD_CONFIG);
      }
      return firebase.database();
    } catch (e) {
      return null;
    }
  }
  function savePin(id, pinned) {
    var database = db();
    if (!database || !id) return;
    database.ref('quotes/custom/' + id).update({ pinned: pinned }).then(function () {
      setStatus(pinned ? 'Pinned.' : 'Unpinned.');
    }).catch(function () {
      setStatus('Could not update that quote. Publish the /quotes rules, then try again.');
    });
  }
  function removeQuote(id) {
    var database = db();
    if (!database || !id) return;
    database.ref('quotes/custom/' + id).remove().then(function () {
      setStatus('Removed from the shared pool.');
    }).catch(function () {
      setStatus('Could not remove that quote.');
    });
  }
  function addQuote(text, author, pinned) {
    var database = db();
    if (!database) {
      setStatus('Quotes need Firebase before they can be saved.');
      return;
    }
    var quoteUser = firebase.auth && firebase.auth().currentUser;
    database.ref('quotes/custom').push({
      text: text,
      author: author,
      pinned: pinned,
      uid: quoteUser ? quoteUser.uid : '',
      createdAt: firebase.database.ServerValue.TIMESTAMP
    }).then(function () {
      setStatus('Added to the shared pool.');
      var input = document.getElementById('quoteInput');
      var authorInput = document.getElementById('quoteAuthorInput');
      var pin = document.getElementById('quotePin');
      if (input) input.value = '';
      if (authorInput) authorInput.value = '';
      if (pin) pin.checked = false;
    }).catch(function () {
      setStatus('Could not add that quote. Sign in as the webmaster and publish the /quotes rules.');
    });
  }
  function pinCurrent() {
    if (!current) return;
    if (current.id) {
      savePin(current.id, true);
      return;
    }
    var existing = null;
    for (var i = 0; i < custom.length; i++) {
      if (custom[i].text === current.text && custom[i].author === current.author) {
        existing = custom[i];
        break;
      }
    }
    if (existing) {
      savePin(existing.id, true);
      return;
    }
    addQuote(current.text, current.author, true);
  }
  function setOwner(on) {
    owner = !!on;
    if (form) form.hidden = !owner;
  }

  nextBtn.addEventListener('click', showNext);
  if (form) {
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      if (!owner) return;
      var input = document.getElementById('quoteInput');
      var authorInput = document.getElementById('quoteAuthorInput');
      var pin = document.getElementById('quotePin');
      var text = input ? input.value.replace(/\s+/g, ' ').trim() : '';
      var author = authorInput ? authorInput.value.replace(/\s+/g, ' ').trim() : '';
      if (!text || !author) return;
      if (text.length > 240 || author.length > 60) {
        setStatus('Keep the quote under 240 characters and the author under 60.');
        return;
      }
      addQuote(text, author, !!(pin && pin.checked));
    });
  }
  var pinCurrentBtn = document.getElementById('quotePinCurrent');
  if (pinCurrentBtn) pinCurrentBtn.addEventListener('click', pinCurrent);
  document.addEventListener('mondo-owner', function (event) {
    setOwner(event.detail && event.detail.on);
  });
  if (window.MONDO_MEMBER && typeof window.MONDO_MEMBER.isOwner === 'function') {
    setOwner(window.MONDO_MEMBER.isOwner());
  }
  window.addEventListener('pageshow', function (event) {
    if (event.persisted) showNext();
  });

  function attachQuotes() {
    var database = db();
    if (!database || attachQuotes.wired) return false;
    attachQuotes.wired = true;
    database.ref('quotes/custom').on('value', function (snap) {
      applyCustom(snap);
    }, function () {
      if (!committed) commit();
    });
    return true;
  }
  if (readCache() || !db()) commit();
  else preview();
  if (!attachQuotes()) {
    document.addEventListener('mondo-firebase', function () {
      if (!committed) commit();
      attachQuotes();
    });
  }
  setTimeout(function () {
    if (!committed) commit();
  }, 800);
})();
