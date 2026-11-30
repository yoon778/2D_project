const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const sharp = require('sharp')
const {poses: original} = require('./bake-eight.cjs')
const {buildStationaryCells} = require('../../r2sf-front-right.cjs')

const batLength = 20

function armed(pose, right, grip, angle) {
  const radians = angle * Math.PI / 180
  const tip = [grip[0] + Math.round(batLength * Math.cos(radians)),
    grip[1] + Math.round(batLength * Math.sin(radians))]
  return {...pose, shoulder: right[0], right, grip, tip}
}

const load = armed({...original[1], head: [-4,3,-1], pack: [32,42]},
  [[35,43],[28,51],[27,45]], [29,43], 158)
const coil = armed({...original[2], head: [-3,3,-1], pack: [34,41]},
  [[37,42],[29,50],[28,43]], [30,41], 194)
const lead = armed({
  ...original[3], head: [-1,2,0],
  legs: [[[47,56],[43,66],[46,74]],[[54,55],[57,64],[56,73]]]
}, [[40,41],[32,49],[36,42]], [38,40], 229)
const drive = armed({
  ...original[3], head: [1,1,0], pack: [39,40],
  legs: [[[49,56],[48,65],[46,74]],[[55,55],[59,64],[56,73]]]
}, [[43,40],[47,50],[53,43]], [56,41], 284)
const release = armed({
  ...original[4],
  head: [4,0,1], pack: [40,41],
  torso: [[38,45],[43,39],[49,35],[56,35],[61,39],[63,45],[62,51],[57,57],[51,60],[44,57]],
  chest: [[45,39],[51,37],[58,38],[60,44],[57,50],[47,53],[42,48]],
  legs: [[[51,57],[50,65],[46,74]],[[56,56],[60,64],[56,73]]]
}, [[45,39],[54,47],[60,43]], [63,41], 334)
const contact = armed({
  ...original[4],
  head: [6,1,1], pack: [42,42],
  torso: [[40,45],[46,39],[52,36],[58,36],[63,40],[65,46],[64,51],[59,57],[53,60],[46,58]],
  chest: [[47,40],[53,38],[60,39],[62,45],[58,51],[48,54],[43,49]],
  belt: [[45,54],[52,56],[62,52],[61,56],[54,61],[46,59]],
  legs: [[[52,58],[51,66],[46,74]],[[58,57],[62,64],[56,73]]],
  left: [[56,42],[60,48],[62,54]], parcel: [56,51], carry: [62,57]
}, [[48,40],[56,45],[62,42]], [65,41], 29)
const pass = armed({
  ...original[5],
  head: [6,2,1], pack: [42,44],
  legs: [[[51,59],[48,66],[46,74]],[[56,58],[60,65],[56,73]]]
}, [[46,41],[55,46],[62,45]], [65,46], 50)
const cross = armed({
  ...original[5],
  head: [4,3,1]
}, [[45,42],[54,48],[58,45]], [61,46], 79)
const across = armed({...original[6], head: [2,4,0]}, [[43,43],[49,50],[49,55]], [50,57], 125)
const finish = armed({...original[7], head: [1,3,0]}, [[40,43],[38,51],[36,54]], [35,55], 164)
const lower = armed({...original[7], head: [0,2,0]}, [[39,43],[34,50],[35,55]], [37,56], 137)
const lowerToHip = armed({...original[7], head: [0,1,0]}, [[39,43],[35,51],[37,55]], [39,56], 107)
const recoil = armed({
  ...contact,
  head: [5,2,1],
}, [[46,41],[52,49],[57,46]], [60,45], 27)
const retract = armed({...original[6], head: [3,3,1]}, [[43,43],[45,51],[50,49]], [53,49], 52)
const returnToSide = armed({...original[7], head: [1,3,0]}, [[41,43],[38,51],[43,53]], [45,55], 80)
const settle = armed({...original[7], head: [0,2,0]}, [[39,43],[34,51],[36,55]], [38,57], 103)
const poses = [
  null, load, coil, lead, drive, release, contact,
  pass, cross, across, finish, lower, lowerToHip, null,
  recoil, retract, returnToSide, settle
]
const cellSize = 96
const output = path.resolve(__dirname, '../../../../game/assets/combat/r2sf8-swing-front-right.png')

async function bake(file, empty) {
  const {cells, contacts, pixels, width, height} = await buildStationaryCells(poses, poses.length, {empty})
  assert.deepEqual([width, height], [1728, 96])
  assert.equal(new Set(cells.map(cell => cell.toString('base64'))).size, poses.length - 1)
  assert(cells[13].equals(cells[0]), 'last recovery cell matches idle exactly')
  assert(contacts.every(({left, right}) => right && (empty || left)), 'hands hold their equipment')
  for (const pose of poses.filter(Boolean)) {
    const [shoulder, elbow, wrist] = pose.right
    assert.deepEqual(pose.shoulder, shoulder, 'shoulder shares the upper arm joint')
    assert(Math.hypot(wrist[0] - elbow[0], wrist[1] - elbow[1]) >= 3, 'visible forearm')
    assert(Math.hypot(wrist[0] - pose.grip[0], wrist[1] - pose.grip[1]) <= 4, 'hand joins the forearm')
    assert(Math.abs(Math.hypot(pose.tip[0] - pose.grip[0], pose.tip[1] - pose.grip[1]) - batLength) <= .65,
      'bat length stays fixed within pixel rounding')
    assert.deepEqual(pose.feet, original[4].feet, 'planted feet through the stationary swing')
  }
  const swingAngles = poses.slice(1,11).map(({grip, tip}) =>
    Math.atan2(tip[1] - grip[1], tip[0] - grip[0]))
  for (const [index, angle] of swingAngles.slice(1).entries()) {
    const change = (angle - swingAngles[index] + 2 * Math.PI) % (2 * Math.PI)
    assert(change > 0 && change < Math.PI / 3, 'swing follows one continuous arc')
  }
  for (const cell of cells) {
    for (const [row, left, right] of [[80,42,51], [79,52,62]]) {
      const start = (row * cellSize + left) * 4, end = (row * cellSize + right + 1) * 4
      assert(cell.subarray(start, end).equals(cells[0].subarray(start, end)), 'planted sole pixels')
    }
    for (let i = 0; i < cellSize; i++) {
      for (const pixel of [i, cellSize * (cellSize - 1) + i, cellSize * i, cellSize * (i + 1) - 1]) {
        assert.equal(cell[pixel * 4 + 3], 0, 'cell edge clips sprite')
      }
    }
  }
  if (process.argv.includes('--check')) {
    const actual = await sharp(await fs.readFile(file)).ensureAlpha().raw().toBuffer({resolveWithObject: true})
    assert.deepEqual([actual.info.width, actual.info.height], [width, height])
    assert(actual.data.equals(pixels), 'game sheet matches the authored swing')
  } else {
    await sharp(pixels, {raw: {width, height, channels: 4}}).png().toFile(file)
  }
  console.log(file)
}

async function main() {
  await bake(output, false)
  await bake(output.replace(/\.png$/, '-empty.png'), true)
}

if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1 })
module.exports = {poses}
