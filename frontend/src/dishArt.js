// Every dish gets a picture: a real photo from /public/dishes when one is listed in index.json,
// otherwise an illustrated plate chosen from the dish name. Order matters: the first match wins.
const ART = [
  [/dosa/, '🥞', 38], [/idli/, '🍲', 45], [/medu vada/, '🍩', 35], [/vada pav|dabeli/, '🍔', 28],
  [/pav bhaji/, '🍛', 12], [/pani puri/, '🥟', 150], [/bhel|chaat/, '🥗', 95], [/biryani/, '🍚', 30],
  [/jeera rice|lemon rice|khichdi/, '🍚', 48], [/fried rice/, '🍳', 42], [/noodles/, '🍜', 44],
  [/manchurian|chilli paneer/, '🥡', 8], [/kung pao/, '🍗', 14], [/kathi roll/, '🌯', 30],
  [/paratha|bhature/, '🫓', 40], [/thali/, '🍱', 25], [/upma/, '🥣', 50], [/salad|bowl|quinoa/, '🥗', 135],
  [/prawn/, '🍤', 18], [/crab/, '🦀', 5], [/fish/, '🐟', 200], [/mutton|rogan/, '🍖', 10],
  [/chicken/, '🍗', 20], [/paneer|dal|masala/, '🍛', 22], [/gulab|rasmalai/, '🍮', 335],
  [/brownie/, '🍫', 20], [/custard/, '🍨', 320], [/chikki/, '🥜', 36],
]

export const dishArt = name => {
  const hit = ART.find(([re]) => re.test(String(name).toLowerCase()))
  return hit ? { emoji: hit[1], hue: hit[2] } : { emoji: '🍽️', hue: 25 }
}

// "Kadai Paneer (Large)" -> "kadai-paneer", the photo file name
export const dishSlug = name => String(name).toLowerCase()
  .replace(/\s*\((combo|large|regular|special)\)$/, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
