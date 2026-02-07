# Seracon MaiMai - Project Plan

## 1. Vision
Create a 2D side-scrolling belt-action game where the player controls Seracon MaiMai,
a snail carrying a ceramic capacitor, fighting board noise and enemies on a PCB world.
The player evolves into Aluminum Electrolytic MaiMai after collecting enough items,
unlocking temporary overpower mode.

## 2. Design Pillars
- Readable combat: clear hitboxes, startup, active, and recovery windows.
- Momentum run: keep forward pressure with short fights and pickups.
- Power fantasy spike: evolution mode is dramatic, time-limited, and rewarding.
- Tight scope first: MVP before content expansion.

## 3. Core Loop
1. Move forward through a scrolling PCB lane.
2. Defeat enemies and avoid hazards.
3. Collect items to fill evolution gauge.
4. Trigger evolution and clear harder waves quickly.
5. Reach checkpoint and repeat.

## 4. MVP Features (Target)
- Player movement: left/right + lane up/down (belt-action depth lane).
- Basic actions: normal attack, dash, damage reaction, death.
- Enemy wave spawner: at least 3 enemy behavior patterns.
- Item drops: evolution charge pickups.
- Evolution system:
  - Trigger at required item count.
  - Form swap (ceramic -> aluminum electrolytic).
  - Boosted damage, speed, and poise for a limited duration.
- Stage flow:
  - One playable stage with scrolling background and endpoint.
  - Simple UI: HP, evolution gauge, timer.
- Win/lose states and restart.

## 5. Gameplay Spec (Initial)
- Camera: side scroll with soft follow on player X.
- Lane model: pseudo-depth with 3 to 5 Y lanes.
- Combat model:
  - Melee hit confirm.
  - Invuln frames after getting hit.
  - Knockback for enemies.
- Evolution mode:
  - Required pickups: configurable value (default 10).
  - Duration: configurable value (default 12s).
  - Multipliers: damage 2.5x, move speed 1.25x, knockback resist 1.5x.

## 6. Item Catalog (Feature and Function)
Item behavior is data-driven and each item has a clear gameplay role.

### 6.1 Global Pickup Rules
- `evo_charge`: increases evolution gauge.
- `instant`: immediate effect on pickup.
- `buff`: timed effect (default 6s to 12s, configurable).
- `utility`: non-damage tactical effect.
- Drop weighting is stage-configurable; rare items appear from elite enemies or breakable objects.

### 6.2 Item Definitions
| Item Asset | Feature | Gameplay Function |
| --- | --- | --- |
| `electrolytic_capacitor_blue` | Main evolution resource | `evo_charge +3`, small HP recovery (`+5`) |
| `tantalum_capacitor_orange` | Compact stable capacitor | `evo_charge +2`, short damage resist (`10% / 5s`) |
| `dip_ic_chip` | Logic module | Random minor buff: attack speed, move speed, or crit (`6s`) |
| `breadboard_small` | Prototype board | Spawns temporary helper node that fires weak shots (`8s`) |
| `resistor_axial` | Current limiter | Reduces incoming damage spike (`-20% hit damage / 6s`) |
| `toroidal_inductor` | Magnetic coil | Increases knockback power and poise (`8s`) |
| `heatsink_aluminum` | Thermal control | Extends active evolution time by `+2s` (if evolved) |
| `led_red` | Indicator pulse | Raises critical chance (`+15% / 8s`) |
| `transistor_to220` | Power switching | Flat attack boost (`+20% / 8s`) |
| `diode_axial` | One-way protection | Front-hit guard effect, blocks one projectile or weak hit |
| `tact_switch_blue` | Trigger switch | Resets dash cooldown and gives short i-frame bonus (`0.3s`) |
| `audio_usb_cable` | Conductive link | Chain spark to nearby enemy on hit (`utility AoE`) |
| `battery_9v` | High-value energy pack | Large gauge gain (`evo_charge +5`) |
| `soldering_iron` | Heat tool | Adds burn damage over time to normal attack (`6s`) |
| `wire_stripper` | Exposure tool | Applies defense down debuff to target (`-15% / 6s`) |
| `side_cutter` | Cut tool | Bonus damage vs low-HP enemies (execute threshold `<=15%`) |
| `relay_blue` | Circuit relay | Pickup magnet radius increase (`+40% / 10s`) |
| `toolbox_metal` | Utility cache | Rare all-in-one: HP small heal + `evo_charge +2` + random buff |

### 6.3 MVP Activation Scope
- MVP enabled items (first pass): `electrolytic_capacitor_blue`, `battery_9v`, `transistor_to220`, `resistor_axial`, `relay_blue`.
- Post-MVP wave 2 items: all remaining items from the table.

## 7. Enemy and Hazard Draft
- Noise Spark: fast, low HP, rushes player.
- Trace Worm: medium HP, patrol + short leap.
- Spike Blob: slow, tanky, contact damage.
- PCB Hazard:
  - Arc zone: periodic electric pulse.
  - Crack zone: movement slow + damage over time.

## 8. Content and Data Model
- Data-driven configs in JSON/YAML for:
  - Player stats per form.
  - Enemy stats and behavior params.
  - Evolution rules.
  - Item definitions, rarity weights, and effect parameters.
  - Stage wave timelines.
- Animation states per entity:
  - idle, walk, attack, hit, down, recover, skill, evolve.

## 9. Technical Plan
- Code modules:
  - core/game_loop
  - entities/player
  - entities/enemy
  - combat/hitbox
  - systems/item_drop
  - systems/item_effect
  - systems/spawn
  - systems/evolution
  - ui/hud
  - content/stages
- Asset pipeline:
  - raw assets in asset/
  - extracted runtime assets in asset/runtime/
  - game-ready mapped outputs in asset/runtime/game_ready/

## 10. Milestones
- M0 Foundation
  - Project bootstrap, game loop, input, camera, collision basics.
- M1 Combat Slice
  - Player attacks, one enemy, damage and knockback.
- M2 Stage Slice
  - Scrolling stage, wave spawns, core pickups.
- M3 Evolution Slice
  - Form swap, boosted stats, timer, VFX/SFX placeholder.
- M4 Polish MVP
  - HUD, balancing pass, fail/win flow, bug fix pass.

## 11. Task Breakdown (Immediate)
- [x] Define engine/framework and scaffold project structure.
- [x] Integrate current extracted sprite groups and state mapping.
- [x] Implement player controller and lane movement.
- [x] Implement hitbox/hurtbox with debug visualization.
- [x] Implement enemy base class and first 3 enemy behaviors.
- [x] Implement item drop table and core item effects (MVP 5 items).
- [x] Implement evolution gauge, trigger, and rollback.
- [x] Build one full stage with checkpoint and clear condition.

## 12. Acceptance Criteria (MVP)
- 10+ minutes stable play without crash.
- Full stage clear is possible with and without evolution mode.
- Evolution mode clearly changes combat power and visuals.
- Enabled MVP items have visible and testable effect differences.
- All core states are animated and readable.

## 13. Risks and Mitigations
- Risk: asset inconsistency across sheets.
  - Mitigation: keep extraction script data-driven and role-tagged.
- Risk: combat feels floaty.
  - Mitigation: tune hitstop, recovery, and knockback early.
- Risk: item effect complexity causes balancing drift.
  - Mitigation: lock MVP to 5 items and tune before wave 2 rollout.
- Risk: scope creep.
  - Mitigation: freeze MVP feature list before M3.
