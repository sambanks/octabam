#NO_APP
	.file	"link.c"
	.text
	.align	2
	.globl	bl_owner
	.type	bl_owner, @function
bl_owner:
	move.l 4(%sp),%d0
	move.l #nl_owner,%d1
	tst.l %d1
	jeq .L2
	move.l %d0,4(%sp)
	jra nl_owner
.L2:
	rts
	.size	bl_owner, .-bl_owner
	.align	2
	.globl	bl_linked
	.type	bl_linked, @function
bl_linked:
	move.l 4(%sp),%d1
	move.l #nl_linked,%d0
	tst.l %d0
	jeq .L6
	move.l %d1,4(%sp)
	jra nl_linked
.L6:
	clr.l %d0
	rts
	.size	bl_linked, .-bl_linked
	.align	2
	.globl	bl_map_chain
	.type	bl_map_chain, @function
bl_map_chain:
	move.l 4(%sp),%d1
	move.l #nl_chain,%d0
	tst.l %d0
	jeq .L10
	move.l %d1,4(%sp)
	jra nl_chain
.L10:
	clr.l %d0
	rts
	.size	bl_map_chain, .-bl_map_chain
	.align	2
	.globl	bl_pad
	.type	bl_pad, @function
bl_pad:
	lea (-44,%sp),%sp
	movem.l #31996,(%sp)
	lea nl_owner,%a0
	tst.l %a0
	jeq .L16
	move.l -2147483630,%d0
	tst.l %d0
	jne .L16
	move.l 1175263030,%d5
	tst.l %d5
	jne .L16
	move.l 1175262960,%d0
	subq.l #6,%d0
	tst.l %d0
	jeq .L65
.L16:
	clr.l %d0
.L13:
	movem.l (%sp),#31996
	lea (44,%sp),%sp
	rts
.L65:
	move.b 269161676,%d4
	mvz.b %d4,%d4
	move.l %d4,-(%sp)
	jsr (%a0)
	addq.l #4,%sp
	move.l %d0,%d2
	move.l %d0,%d6
	addq.l #1,%d2
	mov3q.l #7,%d0
	cmp.l %d2,%d0
	jcs .L16
	lea nl_linked,%a2
	tst.l %a2
	jeq .L16
	move.l %d2,%d3
.L17:
	move.l %d3,-(%sp)
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L66
	addq.l #1,%d3
	moveq #8,%d1
	cmp.l %d3,%d1
	jne .L17
.L18:
	move.l lk_target_override,%a5
	move.l lk_background,%a4
	move.l PAD_HELD,%d7
	lea nl_chain,%a3
	tst.l %a3
	jeq .L20
	mov3q.l #1,-(%sp)
	jsr (%a3)
	addq.l #4,%sp
	move.l %d0,%d5
.L20:
	tst.l 52(%sp)
	jne .L21
	cmp.l %d3,%d6
	jcc .L37
.L22:
	move.l %d6,lk_target_override
	cmp.l %d4,%d6
	jeq .L24
	mov3q.l #1,%d0
.L25:
	move.l %d0,lk_background
	tst.l 52(%sp)
	jne .L55
	lea lk_midi_pad,%a2
.L27:
	clr.l -(%sp)
	move.l 52(%sp),-(%sp)
	move.l %d7,PAD_HELD
	jsr (%a2)
	addq.l #8,%sp
	mov3q.l #1,%d0
	cmp.l %d3,%d2
	jcc .L37
	cmp.l %d4,%d2
	jeq .L67
	move.l %d2,lk_target_override
	move.l %d0,lk_background
	addq.l #1,%d2
	jra .L27
.L67:
	move.l %a4,%d0
	move.l %d2,lk_target_override
	move.l %d0,lk_background
	addq.l #1,%d2
	jra .L27
.L35:
	move.l %d2,%a6
	cmp.l %d3,%d2
	jcs .L59
.L30:
	tst.l 52(%sp)
	jne .L26
.L37:
	moveq #15,%d1
	mov3q.l #1,%d0
	and.l 48(%sp),%d1
	lsl.l %d1,%d0
	not.l %d0
	and.l %d7,%d0
	move.l %d0,PAD_HELD
.L23:
	move.l %a5,lk_target_override
	move.l %a4,lk_background
	tst.l %a3
	jeq .L39
	move.l %d5,-(%sp)
	jsr (%a3)
	addq.l #4,%sp
.L39:
	movem.l (%sp),#31996
	mov3q.l #1,%d0
	lea (44,%sp),%sp
	rts
.L66:
	cmp.l %d2,%d3
	jne .L18
	clr.l %d0
	jra .L13
.L55:
	move.l %d6,%a6
	lea lk_midi_pad,%a2
.L28:
	move.l 52(%sp),-(%sp)
	move.l 52(%sp),-(%sp)
	jsr (%a2)
	addq.l #8,%sp
	cmp.l %d6,%a6
	jeq .L29
	addq.l #1,%a6
	cmp.l %d3,%a6
	jcc .L30
	cmp.l %d4,%a6
	jeq .L57
	move.l %a6,%a0
	mov3q.l #1,%d1
	move.l %a0,lk_target_override
	move.l %d1,lk_background
	jra .L28
.L29:
	moveq #63,%d0
	cmp.l lk_record_step.l,%d0
	jcs .L35
	move.l #nl_record_sync,%d1
	tst.l %d1
	jeq .L35
	move.l %d6,-(%sp)
	jsr nl_record_sync
	move.l %d2,%a6
	addq.l #4,%sp
	cmp.l %d3,%d2
	jcc .L30
.L59:
	cmp.l %d4,%d2
	jeq .L57
	move.l %d2,%a0
	mov3q.l #1,%d1
	move.l %a0,lk_target_override
	move.l %d1,lk_background
	jra .L28
.L21:
	move.l %d6,-(%sp)
	jsr lk_record_begin
	addq.l #4,%sp
	cmp.l %d3,%d6
	jcs .L22
.L26:
	jsr lk_record_end
	jra .L23
.L57:
	move.l %d4,%a0
	move.l %a4,%d1
	move.l %a0,lk_target_override
	move.l %d1,lk_background
	jra .L28
.L24:
	move.l %a4,%d0
	jra .L25
	.size	bl_pad, .-bl_pad
	.align	2
	.globl	bl_has
	.type	bl_has, @function
bl_has:
	lea (-12,%sp),%sp
	mov3q.l #7,%d0
	movem.l #1036,(%sp)
	move.l 16(%sp),%d2
	cmp.l %d2,%d0
	jcs .L69
	moveq #15,%d0
	cmp.l 20(%sp),%d0
	jcs .L69
	lea nl_owner,%a0
	tst.l %a0
	jeq .L91
	move.l %d2,-(%sp)
	jsr (%a0)
	addq.l #4,%sp
	move.l %d0,%d3
	move.l %d0,%d2
	addq.l #1,%d3
	mov3q.l #7,%d0
	cmp.l %d3,%d0
	jcs .L73
	lea nl_linked,%a2
	tst.l %a2
	jne .L74
.L73:
	cmp.l %d3,%d2
	jcc .L69
.L72:
	move.l 20(%sp),%d0
	lsl.l #3,%d0
	move.l %d0,%d1
	add.l %d2,%d1
	lsl.l #5,%d1
	move.l %d1,%a1
	add.l #lk_bank+30,%a1
.L76:
	lea (-30,%a1),%a0
.L78:
	mvz.b (%a0)+,%d1
	cmp.l #255,%d1
	jne .L80
	cmp.l %a0,%a1
	jne .L78
	addq.l #1,%d2
	lea (32,%a1),%a1
	cmp.l %d2,%d3
	jhi .L76
.L69:
	movem.l (%sp),#1036
	clr.l %d0
	lea (12,%sp),%sp
	rts
.L91:
	move.l %d2,%d3
	mov3q.l #7,%d0
	addq.l #1,%d3
	cmp.l %d2,%d0
	jeq .L92
	lea nl_linked,%a2
	tst.l %a2
	jeq .L72
.L74:
	move.l %d3,-(%sp)
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L73
	addq.l #1,%d3
	moveq #8,%d0
	cmp.l %d3,%d0
	jne .L74
	cmp.l %d3,%d2
	jcs .L72
	jra .L69
.L80:
	movem.l (%sp),#1036
	mov3q.l #1,%d0
	lea (12,%sp),%sp
	rts
.L92:
	move.l 20(%sp),%d0
	mov3q.l #7,%d2
	lsl.l #3,%d0
	move.l %d0,%d1
	add.l %d2,%d1
	lsl.l #5,%d1
	move.l %d1,%a1
	add.l #lk_bank+30,%a1
	jra .L76
	.size	bl_has, .-bl_has
	.align	2
	.globl	bl_clip
	.type	bl_clip, @function
bl_clip:
	lea (-28,%sp),%sp
	movem.l #3196,(%sp)
	move.l 32(%sp),%d2
	move.l 40(%sp),%d6
	lea nl_owner,%a0
	tst.l %a0
	jeq .L94
	move.l %d6,-(%sp)
	jsr (%a0)
	addq.l #4,%sp
	move.l %d0,%d6
.L94:
	move.l %d6,%d3
	mov3q.l #7,%d0
	addq.l #1,%d3
	cmp.l %d3,%d0
	jcs .L93
	lea nl_linked,%a2
	tst.l %a2
	jne .L135
.L93:
	movem.l (%sp),#3196
	lea (28,%sp),%sp
	rts
.L135:
	move.l %d3,%d5
.L97:
	move.l %d5,-(%sp)
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L136
	addq.l #1,%d5
	moveq #8,%d1
	cmp.l %d5,%d1
	jne .L97
.L99:
	cmp.l %d6,%d5
	jls .L101
	move.l 36(%sp),%d0
	move.l %d0,%d1
	lsl.l #3,%d1
	move.l count,%d3
	move.l %d5,%d4
	lea clip,%a2
	sub.l %d6,%d4
	clr.l %d0
	add.l %d6,%d1
	lsl.l #5,%d1
	move.l %d1,%a1
	add.l #lk_bank,%a1
.L102:
	moveq #41,%d1
	sub.l %a0,%a0
	cmp.l %d2,%d1
	jeq .L105
.L110:
	moveq #40,%d1
	cmp.l %d2,%d1
	jeq .L103
	moveq #39,%d1
	cmp.l %d2,%d1
	jeq .L107
	addq.l #1,%a0
	moveq #32,%d1
	cmp.l %a0,%d1
	jne .L110
.L106:
	addq.l #1,%d0
	lea (32,%a1),%a1
	lea (32,%a2),%a2
	cmp.l %d0,%d4
	jne .L102
.L101:
	moveq #41,%d0
	cmp.l %d2,%d0
	jne .L93
	sub.l %d6,%d5
	move.l %d5,count
	movem.l (%sp),#3196
	lea (28,%sp),%sp
	rts
.L105:
	lea (%a1,%a0.l),%a3
	moveq #32,%d1
	move.b (%a3),(%a2,%a0.l)
	addq.l #1,%a0
	cmp.l %a0,%d1
	jeq .L106
	lea (%a1,%a0.l),%a3
	moveq #32,%d1
	move.b (%a3),(%a2,%a0.l)
	addq.l #1,%a0
	cmp.l %a0,%d1
	jne .L105
	jra .L106
.L103:
	st %d1
	move.b %d1,(%a1,%a0.l)
	addq.l #1,%a0
	moveq #32,%d1
	cmp.l %a0,%d1
	jeq .L106
	st %d1
	move.b %d1,(%a1,%a0.l)
	addq.l #1,%a0
	moveq #32,%d1
	cmp.l %a0,%d1
	jne .L103
	jra .L106
.L109:
	addq.l #1,%a0
	moveq #32,%d1
	cmp.l %a0,%d1
	jeq .L106
.L107:
	cmp.l %d3,%d0
	jcc .L109
	lea (%a2,%a0.l),%a3
	moveq #32,%d1
	move.b (%a3),(%a1,%a0.l)
	addq.l #1,%a0
	cmp.l %a0,%d1
	jne .L107
	addq.l #1,%d0
	lea (32,%a1),%a1
	lea (32,%a2),%a2
	cmp.l %d0,%d4
	jne .L102
	jra .L101
.L136:
	cmp.l %d3,%d5
	jne .L99
	movem.l (%sp),#3196
	lea (28,%sp),%sp
	rts
	.size	bl_clip, .-bl_clip
	.align	2
	.globl	bl_edit_release
	.type	bl_edit_release, @function
bl_edit_release:
	lea (-16,%sp),%sp
	movem.l #1052,(%sp)
	move.l 20(%sp),%d3
	lea nl_owner,%a0
	tst.l %a0
	jeq .L138
	move.l %d3,-(%sp)
	jsr (%a0)
	addq.l #4,%sp
	move.l %d0,%d3
.L138:
	move.l %d3,%d2
	addq.l #1,%d2
	move.l %d2,%d4
	mov3q.l #7,%d0
	cmp.l %d2,%d0
	jcs .L139
	lea nl_linked,%a2
	tst.l %a2
	jne .L140
.L139:
	lea lk_release_one,%a2
	cmp.l %d3,%d4
	jls .L137
.L141:
	move.l %d3,-(%sp)
	jsr (%a2)
	move.l %d2,%d3
	addq.l #4,%sp
	cmp.l %d2,%d4
	jls .L137
.L154:
	move.l %d3,-(%sp)
	jsr (%a2)
	addq.l #1,%d2
	move.l %d2,%d3
	addq.l #4,%sp
	cmp.l %d2,%d4
	jhi .L154
.L137:
	movem.l (%sp),#1052
	lea (16,%sp),%sp
	rts
.L140:
	move.l %d4,-(%sp)
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L139
	addq.l #1,%d4
	moveq #8,%d0
	cmp.l %d4,%d0
	jne .L140
	lea lk_release_one,%a2
	cmp.l %d3,%d4
	jhi .L141
	jra .L137
	.size	bl_edit_release, .-bl_edit_release
	.section	.data,"aw"
	.align	2
	.type	count, @object
	.size	count, 4
count:
	.zero	4
	.local	clip
	.comm	clip,256,1
	.weak	nl_record_sync
	.weak	nl_chain
	.weak	nl_linked
	.weak	nl_owner
	.ident	"GCC: (crosstool-NG UNKNOWN) 14.2.0"
