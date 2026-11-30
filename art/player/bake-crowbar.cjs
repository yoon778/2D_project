// Rebuild crowbar atlases with the approved body, pivots and frame order.
const assert = require('node:assert/strict')
const path = require('node:path')
const sharp = require('sharp')
const {drawCrowbar} = require('./crowbar.cjs')
const {renderWalkAtlas} = require('./consistent-walk.cjs')
const {renderSprint} = require('./bake-sprint.cjs')
const {build, atlas} = require('./r2c8-combat-assets.cjs')
const {buildFullSwing, buildMovingFullSwing, buildStationaryCells} = require('./r2sf-front-right.cjs')
const {poses} = require('./swing-studies/r2sf6-arm/bake-swing.cjs')
const player = require('../../game/assets/player/r1b-courier-atlas-20261104.json')
const combat = require('../../game/assets/combat/r2a-combat-20261106.json')

const assets = path.resolve(__dirname, '../../game/assets')
const parcelHidden = new Set(['back', 'back_right'])
const check = process.argv.includes('--check')
const stationaryOnly = process.argv.includes('--stationary-only')

async function write(directory, source, pixels, empty) {
  const [width, height] = source.canvas_size
  const suffix = empty ? '-crowbar-empty.png' : '-crowbar.png'
  const file = path.join(assets, directory, source.image.replace(/\.png$/, suffix))
  assert.equal(pixels.length, width * height * 4, file)
  let metalPixels = 0
  for (let i = 0; i < pixels.length; i += 4) {
    if (pixels[i] === 177 && pixels[i + 1] === 194 && pixels[i + 2] === 199 && pixels[i + 3] === 255) metalPixels++
  }
  assert(metalPixels > 0, file + ' does not show the steel crowbar')
  if (check) {
    const {data, info} = await sharp(file).ensureAlpha().raw().toBuffer({resolveWithObject: true})
    assert.deepEqual([info.width, info.height], [width, height], file)
    assert(data.equals(pixels), file)
  } else await sharp(pixels, {raw: {width, height, channels: 4}}).png().toFile(file)
}

async function bakeAttacks(facing, walk, empty) {
  const stationary = combat['attack_stationary_' + facing]
  if (facing === 'front_right') {
    const options = {empty, weaponWalk: walk, weaponDraw: (sprite, grip, tip) => drawCrowbar(sprite, 96, grip, tip)}
    const modern = await buildStationaryCells(poses, stationary.canvas_size[0] / 96, options)
    await write('combat', stationary, modern.pixels, empty)
    if (stationaryOnly) return
    const legacy = await buildFullSwing(options)
    const moving = await buildMovingFullSwing(options)
    await write('combat', combat.attack, legacy.pixels, empty)
    await write('combat', combat.attack_walk, moving.pixels, empty)
  } else {
    const modern = await build(facing, walk, {empty, crowbar: true, horizontalSwing: true})
    await write('combat', stationary, atlas(modern.stationary, stationary.canvas_size[0] / 96).b, empty)
    if (stationaryOnly) return
    const legacy = await build(facing, walk, {empty, crowbar: true})
    await write('combat', combat['attack_' + facing], atlas(legacy.stationary, 4).b, empty)
    await write('combat', combat['attack_walk_' + facing], atlas(legacy.moving, 8).b, empty)
  }
}

async function main() {
  const requested = process.argv.slice(2).filter(argument => argument !== '--check' && argument !== '--stationary-only')
  for (const facing of requested.length ? requested : Object.keys(player.frames)) {
    const frames = player.frames[facing]
    assert(frames, 'Unknown facing: ' + facing)
    for (const empty of parcelHidden.has(facing) ? [false] : [false, true]) {
      const walk = await renderWalkAtlas(facing, undefined, {empty, crowbar: true})
      if (!stationaryOnly) {
        const sprint = await renderSprint(facing, empty, {crowbar: true})
        await write('player', player.sources[frames[0].source], walk, empty)
        await write('player', {...player.sprint, image: player.sprint.images[facing]}, sprint.pixels, empty)
      }
      await bakeAttacks(facing, walk, empty)
    }
    console.log(`${facing}: crowbar ${stationaryOnly ? 'stationary melee' : 'idle, walk, sprint and melee'}`)
  }
}

main().catch(error => {console.error(error); process.exitCode = 1})
