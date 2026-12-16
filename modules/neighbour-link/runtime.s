#NO_APP
	.file	"runtime.c"
	.text
	.align	2
	.globl	nl_chain
	.type	nl_chain, @function
nl_chain:
	move.l chain,%d0
	lea (4,%sp),%a0
	move.l (%a0),chain
	rts
	.size	nl_chain, .-nl_chain
	.align	2
	.globl	nl_linked
	.type	nl_linked, @function
nl_linked:
	move.l %d3,-(%sp)
	move.l %d2,-(%sp)
	move.l 1187521622,%d1
	mov3q.l #6,%d3
	move.l 12(%sp),%d0
	subq.l #1,%d0
	move.b -2147483645,%d2
	cmp.l %d0,%d3
	jcs .L8
	move.l %d1,%d0
	add.l #-1073741824,%d0
	cmp.l #16777215,%d0
	jhi .L8
	mvz.b %d2,%d2
	mov3q.l #3,%d0
	cmp.l %d2,%d0
	jcs .L8
	mulu.w #6322,%d2
	move.l 12(%sp),%a0
	add.l #585122,%a0
	add.l %d2,%d1
	add.l %d1,%a0
	move.b (%a0),%d0
	mvz.b %d0,%d0
	subq.l #3,%d0
	tst.l %d0
	jeq .L11
.L8:
	move.l (%sp)+,%d2
	clr.l %d0
	move.l (%sp)+,%d3
	rts
.L11:
	move.l 12(%sp),%d0
	moveq #30,%d3
	move.l (%sp)+,%d2
	muls.l %d3,%d0
	move.l (%sp)+,%d3
	add.l %d0,%d1
	move.l %d1,%a0
	add.l #585580,%a0
	move.b (%a0),%d0
	mov3q.l #1,%d1
	eor.l %d1,%d0
	tst.b %d0
	seq %d0
	mvs.b %d0,%d0
	neg.l %d0
	rts
	.size	nl_linked, .-nl_linked
	.align	2
	.globl	nl_owner
	.type	nl_owner, @function
nl_owner:
	lea (-16,%sp),%sp
	moveq #30,%d1
	movem.l #60,(%sp)
	move.l 20(%sp),%d3
	move.l %d3,%d0
	mov3q.l #6,%d4
	move.l %d0,%a1
	subq.l #1,%a1
	muls.l %d1,%d3
	move.l 1187521622,%d1
	move.l %d1,%a0
	add.l #-1073741824,%a0
	move.b -2147483645,%d2
	cmp.l %a1,%d4
	jcs .L12
.L19:
	mvz.b %d2,%d2
	cmp.l #16777215,%a0
	jhi .L12
	move.w %d2,%d4
	mov3q.l #3,%d5
	mulu.w #6322,%d4
	cmp.l %d2,%d5
	jcs .L12
	add.l %d4,%d1
	move.l %d1,%a0
	add.l #585122,%a0
	add.l %d0,%a0
	move.b (%a0),%d2
	mvz.b %d2,%d2
	cmp.l %d2,%d5
	jeq .L18
.L12:
	movem.l (%sp),#60
	lea (16,%sp),%sp
	rts
.L18:
	add.l #585580,%d1
	move.l %d1,%a0
	add.l %d3,%a0
	move.b (%a0),%d1
	add.l #-30,%d3
	mvz.b %d1,%d1
	subq.l #1,%d1
	tst.l %d1
	jne .L12
	move.l 1187521622,%d1
	move.l %a1,%d0
	move.l %d1,%a0
	move.l %d0,%a1
	move.b -2147483645,%d2
	subq.l #1,%a1
	add.l #-1073741824,%a0
	mov3q.l #6,%d4
	cmp.l %a1,%d4
	jcs .L12
	jra .L19
	.size	nl_owner, .-nl_owner
	.align	2
	.globl	nl_trigger
	.type	nl_trigger, @function
nl_trigger:
	lea (-32,%sp),%sp
	mov3q.l #7,%d0
	movem.l #3324,(%sp)
	move.l 36(%sp),%d4
	move.l 40(%sp),%d5
	move.l 44(%sp),%d6
	move.l 48(%sp),%d7
	cmp.l %d4,%d0
	jcs .L21
	tst.l chain
	jne .L21
	move.l -2147483630,%d0
	tst.l %d0
	jne .L32
	move.l 1175263030,%d0
	tst.l %d0
	jne .L32
	move.l 1175262960,%d0
	subq.l #6,%d0
	tst.l %d0
	jeq .L21
.L32:
	move.l %d4,%d3
	move.l %d3,-(%sp)
	lea nl_linked,%a2
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L42
.L24:
	subq.l #1,%d3
	move.l %d3,-(%sp)
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jne .L24
.L42:
	move.l %d3,%d2
	mov3q.l #7,%d0
	mov3q.l #1,chain
	addq.l #1,%d2
	lea nl_voice_native,%a3
	cmp.l %d2,%d0
	jcs .L29
.L25:
	move.l %d2,-(%sp)
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L29
	cmp.l %d4,%d2
	jeq .L28
	move.l %d7,-(%sp)
	move.l %d6,-(%sp)
	move.l %d5,-(%sp)
	move.l %d2,-(%sp)
	jsr (%a3)
	lea (16,%sp),%sp
.L28:
	addq.l #1,%d2
	moveq #8,%d1
	cmp.l %d2,%d1
	jne .L25
.L29:
	cmp.l %d4,%d3
	jeq .L27
	move.l %d7,-(%sp)
	move.l %d6,-(%sp)
	move.l %d5,-(%sp)
	move.l %d3,-(%sp)
	jsr nl_voice_native
	lea (16,%sp),%sp
.L27:
	clr.l chain
.L21:
	move.l %d4,%d0
	movem.l (%sp),#3324
	lea (32,%sp),%sp
	rts
	.size	nl_trigger, .-nl_trigger
	.align	2
	.globl	nl_tick
	.type	nl_tick, @function
nl_tick:
	move.l -2147483630,%d0
	lea (-76,%sp),%sp
	movem.l #31996,(%sp)
	tst.l %d0
	jne .L43
	move.l 1187521622,%a0
	move.l #-1073741824,%a1
	move.b -2147483644,%d0
	move.b 269161676,%d2
	move.b -2147483645,%d1
	add.l %a0,%a1
	cmp.l #16777215,%a1
	jhi .L43
	mvz.b %d0,%d0
	moveq #15,%d3
	cmp.l %d0,%d3
	jcs .L43
	mvz.b %d1,%d1
	mov3q.l #3,%d3
	cmp.l %d1,%d3
	jcs .L43
	mulu.w #36568,%d0
	move.l #635698,%a1
	mov3q.l #1,%a4
	add.l %a0,%a1
	mvz.b %d2,%d2
	move.l %a1,68(%sp)
	move.l #snapshot+178,%d4
	clr.l 56(%sp)
	lea identity,%a5
	add.l %d0,%a0
	move.l %a0,60(%sp)
	move.l %d2,72(%sp)
	moveq #89,%d2
	add.l 60(%sp),%d1
	sub.l #snapshot,%d0
	lea (2330,%a0),%a0
	move.l %d2,44(%sp)
	move.l 60(%sp),%d5
	sub.l #snapshot-2241,%d5
	move.l %d0,64(%sp)
	move.l %a0,48(%sp)
	move.l %d1,52(%sp)
.L56:
	move.l %a4,-(%sp)
	jsr nl_linked
	addq.l #4,%sp
	tst.l %d0
	jeq .L73
	move.w 58(%sp),%d3
	move.l 52(%sp),%a0
	mulu.w #2330,%d3
	move.l %d3,%a2
	move.l 60(%sp),%d3
	add.l %a2,%d3
	cmp.l 4(%a5),%a0
	jeq .L74
.L57:
	clr.l %d0
.L48:
	move.l 64(%sp),%a6
	add.l %a2,%a6
	sub.l 44(%sp),%d3
	sub.l 44(%sp),%a6
	move.l %d4,%a0
	lea (-89,%a0),%a0
	sub.l #snapshot,%d3
	add.l #268525902,%a6
.L54:
	lea (%a0,%d3.l),%a2
	move.b (%a2),%d1
	lea (%a0,%d5.l),%a1
	lea (%a6,%a0.l),%a3
	tst.l %d0
	jeq .L53
	move.b (%a1),%d2
	move.b (%a0),%d7
	move.b (%a1),%d6
	eor.l %d2,%d7
	move.l %d7,%d2
	not.l %d2
	and.l %d2,%d1
	and.l %d7,%d6
	or.l %d6,%d1
	move.b %d1,(%a2)
	move.b %d1,(%a3)
.L53:
	move.b %d1,(%a1)
	move.b %d1,(%a0)+
	cmp.l %a0,%d4
	jne .L54
	tst.l %d0
	jeq .L55
	move.l 68(%sp),%a1
	mov3q.l #1,(%a1)
	mov3q.l #1,269452696
.L55:
	move.l 52(%sp),%d1
	move.l %d1,4(%a5)
.L47:
	mvz.w #2330,%d2
	moveq #89,%d3
	addq.l #1,%a4
	addq.l #4,%a5
	add.l #89,%d4
	add.l %d2,48(%sp)
	add.l %d3,44(%sp)
	add.l #2241,%d5
	moveq #8,%d0
	cmp.l %a4,%d0
	jne .L56
.L43:
	movem.l (%sp),#31996
	lea (76,%sp),%sp
	rts
.L74:
	move.l %d3,%a0
	move.l %d3,%d7
	move.l 48(%sp),%d6
	sub.l %d3,%d6
	move.b (%a0),%d2
	lea (%a0,%d6.l),%a3
	add.l #89,%d7
	move.b (%a3),%d1
	move.l 44(%sp),%a1
	sub.l %d3,%a1
	add.l #snapshot,%a1
	mvz.b %d2,%d2
	mvz.b %d1,%d1
	cmp.l %d2,%d1
	jne .L49
.L75:
	move.b (%a0),%d1
	mvz.b (%a1,%a0.l),%d2
	addq.l #1,%a0
	mvz.b %d1,%d1
	cmp.l %d1,%d2
	jne .L49
	cmp.l %a0,%d7
	jeq .L47
	move.b (%a0),%d2
	lea (%a0,%d6.l),%a3
	move.b (%a3),%d1
	mvz.b %d2,%d2
	mvz.b %d1,%d1
	cmp.l %d2,%d1
	jeq .L75
.L49:
	cmp.l 72(%sp),%a4
	jne .L57
	move.l 48(%sp),%a0
	move.l %a0,%a1
	move.l %d5,%d6
	neg.l %d6
	lea (89,%a1),%a1
.L52:
	move.b (%a0),%d1
	mvz.b (%a0,%d6.l),%d2
	addq.l #1,%a0
	mvz.b %d1,%d1
	cmp.l %d1,%d2
	jne .L48
	cmp.l %a0,%a1
	jne .L52
	clr.l %d0
	jra .L48
.L73:
	mvz.w #2330,%d2
	clr.l 4(%a5)
	moveq #89,%d3
	move.l %a4,56(%sp)
	moveq #8,%d0
	addq.l #1,%a4
	addq.l #4,%a5
	add.l #89,%d4
	add.l #2241,%d5
	add.l %d2,48(%sp)
	add.l %d3,44(%sp)
	cmp.l %a4,%d0
	jne .L56
	jra .L43
	.size	nl_tick, .-nl_tick
	.align	2
	.globl	nl_record_sync
	.type	nl_record_sync, @function
nl_record_sync:
	lea (-48,%sp),%sp
	mov3q.l #7,%d1
	movem.l #31996,(%sp)
	move.l 1187521622,%d6
	move.b -2147483644,%d0
	move.b -2147483645,%d2
	cmp.l 52(%sp),%d1
	jcs .L76
	move.l %d6,%d1
	add.l #-1073741824,%d1
	cmp.l #16777215,%d1
	jhi .L76
	mvz.b %d0,%d0
	moveq #15,%d1
	cmp.l %d0,%d1
	jcs .L76
	mvz.b %d2,%d2
	move.l %d2,%a6
	mov3q.l #3,%d2
	cmp.l %a6,%d2
	jcs .L76
	mvz.w #2330,%d2
	move.l 52(%sp),%d1
	mulu.w #36568,%d0
	move.l 52(%sp),%a4
	addq.l #1,%a4
	muls.l %d2,%d1
	move.l %d0,%d7
	add.l %d6,%d7
	move.l %d1,%a0
	mov3q.l #7,%d1
	lea (%a0,%d7.l),%a1
	move.l %a1,44(%sp)
	cmp.l 52(%sp),%d1
	jeq .L78
	move.w %a4,%d4
	mvz.w %a4,%d1
	lea snapshot,%a1
	add.l %d2,%a0
	sub.l #snapshot-268525902,%d0
	move.l %d7,%d5
	sub.l %a1,%d5
	lsl.l #2,%d1
	move.l 44(%sp),%d3
	add.l %a0,%d5
	sub.l %a1,%d3
	move.l %d0,%d2
	add.l %a0,%d2
	lea nl_linked,%a3
	mulu.w #89,%d4
	move.l %d1,%a5
	add.l #identity,%a5
	sub.l %d4,%d3
	sub.l %d4,%d5
	sub.l %d4,%d2
	add.l #snapshot+89,%d4
.L79:
	move.l %a4,-(%sp)
	jsr (%a3)
	addq.l #4,%sp
	tst.l %d0
	jeq .L78
	move.l 44(%sp),%a0
	sub.l %d3,%a0
.L80:
	lea (%a0,%d3.l),%a1
	move.b (%a1),%d0
	lea (%a0,%d5.l),%a2
	lea (%a0,%d2.l),%a1
	move.b %d0,(%a2)
	move.b %d0,(%a1)
	move.b %d0,(%a0)+
	cmp.l %a0,%d4
	jne .L80
	lea (%a6,%d7.l),%a0
	addq.l #1,%a4
	move.l %a0,(%a5)+
	moveq #8,%d0
	add.l #-89,%d3
	add.l #2241,%d5
	add.l #2241,%d2
	add.l #89,%d4
	cmp.l %a4,%d0
	jne .L79
.L78:
	move.l %d6,%a0
	add.l #635698,%a0
	mov3q.l #1,(%a0)
	mov3q.l #1,269452696
.L76:
	movem.l (%sp),#31996
	lea (48,%sp),%sp
	rts
	.size	nl_record_sync, .-nl_record_sync
	.section	.data,"aw"
	.align	2
	.type	identity, @object
	.size	identity, 32
identity:
	.zero	32
	.local	snapshot
	.comm	snapshot,712,1
	.align	2
	.type	chain, @object
	.size	chain, 4
chain:
	.zero	4
	.ident	"GCC: (crosstool-NG UNKNOWN) 14.2.0"
