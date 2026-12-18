| KITS client register ABI -> C ABI; platform caller preserves registers.
.text
.global lks_kit_stage
lks_kit_stage:
 move.l %d2,-(%sp)
 move.l %d1,-(%sp)
 move.l %d0,-(%sp)
 jsr lks_scope_stage
 lea 12(%sp),%sp
 rts
.global lks_kit_save
lks_kit_save:
 move.l %d2,-(%sp)
 move.l %d1,-(%sp)
 move.l %d0,-(%sp)
 jsr lks_scope_save
 lea 12(%sp),%sp
 rts
.global lks_kit_reload
lks_kit_reload:
 move.l %d2,-(%sp)
 move.l %d1,-(%sp)
 move.l %d0,-(%sp)
 jsr lks_scope_reload
 lea 12(%sp),%sp
 rts
.global lks_kit_clone
lks_kit_clone:
 move.l %d1,-(%sp)
 move.l %d0,-(%sp)
 jsr lks_scope_clone
 lea 8(%sp),%sp
 rts

.global lks_kit_clip
lks_kit_clip:
 move.l %d0,-(%sp)
 jsr lks_scope_clip
 lea 4(%sp),%sp
 rts

.global lks_kit_edit
lks_kit_edit:
 move.l %d1,-(%sp)
 move.l %d0,-(%sp)
 jsr lks_scope_edit
 lea 8(%sp),%sp
 rts

.global lks_kit_undo
lks_kit_undo:
 move.l %d0,-(%sp)
 jsr lks_scope_undo
 lea 4(%sp),%sp
 rts
