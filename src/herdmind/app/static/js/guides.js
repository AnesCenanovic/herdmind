// The "?" pages: what run purposes, world presets and brains are, in plain words.

import {h} from './core.js';

const GUIDES = {
  purposes: {
    title: 'Run purposes',
    intro: 'Every run lives in a batch: a folder named by date, purpose and a short slug, such as 20261218-eval-islands-final. The purpose says what the batch is for, so you know how much weight its numbers can carry. Each batch also keeps a one-line "why", written when it was started.',
    sections: [
      ['try', ['An early look. Does it run at all? What does a new brain or a new law do? A try batch is often one seed and a short run.', 'Never quote a try batch as a result: one seed tells you little about a world full of chance.'], ['usually 1 seed', 'not a result']],
      ['demo', ['A ready-made catalogue setup, or a batch started from this app: for anyone who wants to look at the simulation.', 'Demo batches are for watching. They are not logged in the run log.'], ['catalogue or app', 'for looking']],
      ['balance', ['Sweeps that tune a world: several seeds of the same setup, run while deciding a world\'s numbers (grid size, counts, kill chances).', 'They answer "is this world in a good state?", not "which brain is better?".'], ['5+ seeds', 'tunes worlds']],
      ['eval', ['The runs a result or a figure in the write-up rests on. At least five seeds per setup, reported as mean ± standard deviation, never a single run.'], ['5+ seeds', 'mean ± std', 'results']],
      ['distill', ['Data runs and training runs for the student: the small local Decider model, trained on the hosted Jev model\'s decisions so it learns to choose the way Jev does.'], ['training data', 'student model']],
    ],
  },
  worlds: {
    title: 'World presets',
    intro: 'A world is a set of laws and numbers: grid size, how many animals start, how grass grows back, when a wolf\'s attack kills, how animals breed and whether disease spreads. The four presets below are ready to run. In Worlds you can start from any of them, change any number and save your own variant.',
    sections: [
      ['micro', ['The smallest, simplest world. Wolves always kill a sheep they reach. An animal breeds alone once it has enough energy. No disease, and no law rewards staying in a group.', 'A good first world: little can go wrong, so you see what a brain does.'], ['25 × 25', '60 sheep · 12 wolves', '100 steps']],
      ['herd', ['Micro, plus one law about groups: every other wolf near a sheep raises the kill chance, and every other sheep near it lowers the chance by the same amount.', 'Here staying together can pay off for both species.'], ['25 × 25', '60 sheep · 12 wolves', '100 steps']],
      ['baseline', ['Micro\'s numbers with harder laws. Wolves kill only half the time, more often with other wolves near the sheep, less often only for a sheep inside a herd. Breeding needs a partner in sight. More, better-fed wolves than micro. A rare disease spreads among neighbours of the same kind.'], ['25 × 25', '60 sheep · 24 wolves', '500 steps']],
      ['islands', ['Baseline\'s laws on a bigger map that is generated rather than scattered. Rock ridges block movement and sight but not sound. Grass starts as islands and grows back slower away from other grass. Sheep start in loose groups on grass, wolves in loose groups out of their sight. Animals see 4 cells and hear movement within 8.'], ['32 × 32', '79 sheep · 31 wolves', '500 steps']],
    ],
  },
  brains: {
    title: 'Brains',
    intro: 'A brain decides for an animal. Each step it is told only what the animal perceives ("wolf 2 cells north") and the world\'s laws, stated as facts, and it is offered a shuffled list of moves. It answers with a probability for every move; the world then rolls the dice. Sheep and wolves can use different brains. A profile is a named set of numbers for a brain, kept in configs/brains/<brain>/<profile>.yaml, so the same brain can be run in more than one way.',
    sections: [
      ['random', ['Gives every offered move the same probability. It is what the world does with no intelligence at all, so any behaviour the other brains show should beat it.'], ['free', 'instant', 'no profile numbers']],
      ['rules', ['Hand-written rules. Favoured moves (flee a nearby wolf, chase a sheep, head for grass, eat when hungry) get a high weight, allowed moves a middle weight, discouraged moves a low one. The rules ignore what the animal hears.'], ['free', 'instant', 'profile: default']],
      ['jev', ['The hosted Jev model, reached over the internet. It reads the perceptions and the laws and returns a probability for each move. It is the teacher: the one the small model learns from.', 'Each decision costs money, so every run has a spending cap, and the app asks before it starts one. Answers are cached, so running the same thing again is free.'], ['paid', 'needs internet', 'profile: default']],
      ['clef', ['Future work: Cloudflare\'s hosted Clef 2 model, meant as a fallback teacher if Jev becomes unavailable. It would be asked exactly the same question as Jev and costs more per decision. It has never been run, and no result uses it.'], ['future work', 'paid', 'needs internet']],
      ['decider', ['The Mapika Decider 2B model, running on this computer. On its own it does not play the game well; trained on Jev\'s decisions (a LoRA adapter) it makes the same top choice as Jev in 92% of held-out decisions on islands.', 'The profile picks the adapter: default is the plain model, lora-jev-islands-v1 is the student in the results, and lora-jev-islands-v1-t093 is the same student with its confidence fitted to Jev\'s. lora-jev-baseline-v1 is the first student, trained on the baseline world. The adapter files are not in the repo.'], ['free', 'runs on this GPU', '4 profiles']],
    ],
  },
};

export function render(main, {args}) {
  const g = GUIDES[args[0]];
  if (!g) throw new Error('No such guide.');
  main.append(h('div', {class: 'page', style: {maxWidth: '880px'}},
    h('a', {href: '#/library', class: 'crumb'}, '‹ Library'),
    h('h1', {class: 'h1', style: {fontSize: '60px'}}, g.title),
    h('p', {style: {fontSize: '17px', lineHeight: 1.65}}, g.intro),
    g.sections.map(([name, texts, chips]) => h('section', {class: 'box', id: name},
      h('h2', {}, name),
      texts.map((t) => h('p', {style: {margin: '0 0 10px', lineHeight: 1.65}}, t)),
      h('div', {class: 'row', style: {gap: '6px'}}, chips.map((c) => h('span', {class: 'chip tag'}, c)))))));
}
