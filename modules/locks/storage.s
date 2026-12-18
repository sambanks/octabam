#NO_APP
	.file	"storage.c"
	.text
	.align	2
	.type	flush, @function
flush:
	move.l active,%d0
	move.l %d2,-(%sp)
	cmp.l #318,%d0
	jhi .L1
	tst.l dirty
	jeq .L1
	move.l %d0,%d1
	moveq #12,%d2
	lsl.l %d2,%d1
	lea lk_bank,%a0
	move.l %d1,%a1
	add.l #working,%a1
.L3:
	move.b (%a0)+,(%a1)+
	cmp.l #lk_bank+4096,%a0
	jne .L3
	moveq #1,%d1
	lea work_valid,%a0
	clr.l dirty
	move.b %d1,(%a0,%d0.l)
.L1:
	move.l (%sp)+,%d2
	rts
	.size	flush, .-flush
	.align	2
	.type	path, @function
path:
	lea (-12,%sp),%sp
	movem.l #3076,(%sp)
	clr.l -(%sp)
	clr.l -(%sp)
	move.l 24(%sp),%a2
	jsr 1073893936
	addq.l #8,%sp
	move.l %d0,%a1
	tst.l %d0
	jeq .L13
	move.b (%a1),%d2
	jeq .L16
	lea pathname,%a3
	clr.l %d1
	move.l %a3,%a0
.L12:
	move.b %d2,(%a0)+
	move.l %d1,%d0
	addq.l #1,%d1
	move.b (%a1,%d1.l),%d2
	jeq .L11
	cmp.l #480,%d1
	jne .L12
.L13:
	movem.l (%sp),#3076
	clr.l %d0
	lea (12,%sp),%sp
	rts
.L11:
	addq.l #2,%d0
.L10:
	moveq #47,%d2
	move.b %d2,(%a3,%d1.l)
	move.b (%a2),%d1
	jeq .L14
	move.l %d0,%a0
	add.l #pathname,%a0
.L15:
	move.b %d1,(%a0)+
	addq.l #1,%a2
	addq.l #1,%d0
	move.b (%a2),%d1
	jeq .L14
	cmp.l #511,%d0
	jne .L15
.L14:
	clr.b %d1
	move.b %d1,(%a3,%d0.l)
	tst.b (%a2)
	seq %d0
	movem.l (%sp),#3076
	mvs.b %d0,%d0
	neg.l %d0
	lea (12,%sp),%sp
	rts
.L16:
	mov3q.l #1,%d0
	clr.l %d1
	lea pathname,%a3
	jra .L10
	.size	path, .-path
	.section	.rodata.str1.1,"aMS",@progbits,1
.LC0:
	.string	"locks.work"
.LC1:
	.string	"locks.bak"
	.text
	.align	2
	.type	recovery_backup, @function
recovery_backup:
	link.w %fp,#-512
	move.l %a2,-(%sp)
	pea .LC0
	lea path,%a2
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L27
	lea pathname,%a1
	move.b (%a1),%d1
	jeq .L32
	lea (-512,%fp),%a0
	clr.l %d0
.L30:
	move.b %d1,(%a0)+
	addq.l #1,%d0
	move.b (%a1,%d0.l),%d1
	jeq .L29
	cmp.l #511,%d0
	jne .L30
.L29:
	clr.b %d1
	add.l %fp,%d0
	move.l %d0,%a0
	move.b %d1,-512(%a0)
	pea .LC1
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L27
.L45:
	clr.l -(%sp)
	pea -512(%fp)
	pea pathname
	jsr 1073832840
	lea (12,%sp),%sp
	not.l %d0
	add.l %d0,%d0
	subx.l %d0,%d0
	neg.l %d0
.L27:
	move.l -516(%fp),%a2
	unlk %fp
	rts
.L32:
	clr.b %d1
	clr.l %d0
	add.l %fp,%d0
	move.l %d0,%a0
	move.b %d1,-512(%a0)
	pea .LC1
	jsr (%a2)
	addq.l #4,%sp
	tst.l %d0
	jeq .L27
	jra .L45
	.size	recovery_backup, .-recovery_backup
	.align	2
	.type	refresh_active.part.0, @function
refresh_active.part.0:
	move.l 4(%sp),%d0
	lea work_valid,%a0
	tst.b (%a0,%d0.l)
	jeq .L47
	mvz.w %d0,%d0
	moveq #12,%d1
	lea lk_bank,%a0
	lsl.l %d1,%d0
	move.l %d0,%a1
	add.l #working,%a1
.L48:
	move.b (%a1)+,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L48
.L49:
	clr.l dirty
	rts
.L47:
	lea lk_bank,%a0
.L50:
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jeq .L49
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L50
	jra .L49
	.size	refresh_active.part.0, .-refresh_active.part.0
	.align	2
	.type	body, @function
body:
	lea (-52,%sp),%sp
	movem.l #31996,(%sp)
	tst.l 56(%sp)
	jeq .L57
	lea bindings,%a1
	lea bound,%a0
	move.l #bindings+256,%d4
.L58:
	moveq #24,%d1
	addq.l #4,%a0
	move.l (%a1)+,%d0
	move.l %d0,%d3
	lsr.l %d1,%d3
	move.l %d0,%d1
	move.l %d0,%d2
	clr.w %d1
	swap %d1
	lsr.l #8,%d2
	move.b %d3,-4(%a0)
	move.b %d0,-1(%a0)
	move.b %d2,-2(%a0)
	move.b %d1,-3(%a0)
	cmp.l %d4,%a1
	jne .L58
	pea 256.w
	pea bound
	pea file
	jsr 1073833656
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jne .L61
.L62:
	lea bound,%a2
	lea bound+256,%a1
	move.l %a2,%a0
.L60:
	mvz.w #318,%d0
	cmp.l (%a0)+,%d0
	jcs .L61
	cmp.l %a1,%a0
	jne .L60
	lea bound,%a0
	mov3q.l #-1,%d0
.L64:
	mvz.b (%a0)+,%d1
	moveq #8,%d2
	eor.l %d1,%d0
.L63:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%d2
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %d2
	jne .L63
	cmp.l %a1,%a0
	jne .L64
	move.l %d0,%d6
	not.l %d6
	tst.l 60(%sp)
	jne .L65
.L70:
	mvz.w #272,%d4
	sub.l %a4,%a4
	clr.l %d7
	lea (44,%sp),%a2
	tst.l 56(%sp)
	jne .L96
.L95:
	cmp.l 64(%sp),%d4
	jcc .L98
	move.l 64(%sp),%d0
	mov3q.l #7,%d1
	sub.l %d4,%d0
	cmp.l %d0,%d1
	jcc .L61
	pea 8.w
	move.l %a2,-(%sp)
	pea file
	jsr 1073833316
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jne .L61
	move.l 44(%sp),%a5
	move.l 48(%sp),%d3
	cmp.l #318,%a5
	jhi .L61
	move.l %d3,%d0
	mov3q.l #2,%d1
	subq.l #1,%d0
	cmp.l %d0,%d1
	jcs .L61
	tst.l %d7
	jeq .L75
	cmp.l %a5,%d2
	jcc .L61
.L75:
	move.l %d6,%d0
	addq.l #1,%d7
	addq.l #8,%d4
	not.l %d0
	move.l %a2,%a1
	lea (52,%sp),%a6
.L77:
	mvz.b (%a1)+,%d1
	move.w #8,%a0
	eor.l %d1,%d0
.L76:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%a0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %a0
	jne .L76
	cmp.l %a6,%a1
	jne .L77
	mov3q.l #1,%d1
	and.l %d3,%d1
	move.l %d0,%d6
	not.l %d6
	move.l %d1,%a3
	btst #0,%d3
	jeq .L100
	move.l 64(%sp),%d0
	sub.l %d4,%d0
	cmp.l #4095,%d0
	jls .L61
	mvz.w %a5,%d0
	moveq #12,%d1
	mov3q.l #2,%d5
	lsl.l %d1,%d0
	move.l %d0,%d2
	add.l #working,%d2
	tst.l 56(%sp)
	jeq .L80
.L138:
	pea 4096.w
	move.l %d2,-(%sp)
	pea file
	jsr 1073833656
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jne .L61
	move.l %d2,%a1
	move.l %d6,%d0
	add.l #4096,%d2
	not.l %d0
.L82:
	mvz.b (%a1)+,%d1
	move.w #8,%a0
	eor.l %d1,%d0
.L81:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%a0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %a0
	jne .L81
	cmp.l %a1,%d2
	jne .L82
	move.l %d0,%d6
	not.l %d6
.L83:
	add.l #4096,%d4
.L78:
	subq.l #1,%d5
	tst.l %d5
	jne .L130
.L90:
	addq.l #1,%a4
	move.l %a5,%d2
.L141:
	tst.l 56(%sp)
	jeq .L95
	jra .L96
.L57:
	pea 256.w
	pea bound
	pea file
	jsr 1073833316
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jeq .L62
.L61:
	mov3q.l #-1,%d6
.L56:
	move.l %d6,%d0
	movem.l (%sp),#31996
	lea (52,%sp),%sp
	rts
.L96:
	cmp.l #318,%a4
	jhi .L98
	lea work_valid,%a0
	move.b (%a0,%a4.l),%d3
	lea save_valid,%a0
	tst.b (%a0,%a4.l)
	jne .L136
	tst.b %d3
	jne .L137
	addq.l #1,%a4
	jra .L96
.L100:
	mov3q.l #1,%a3
	mov3q.l #1,%d5
.L130:
	move.l %a3,%d1
	add.l %d1,%d1
	move.l %d1,%d0
	move.l %d1,%a3
	and.l %d3,%d0
	tst.l %d0
	jeq .L92
	move.l 64(%sp),%d0
	sub.l %d4,%d0
	cmp.l #4095,%d0
	jls .L61
	mvz.w %a5,%d2
	moveq #12,%d0
	lsl.l %d0,%d2
	add.l #saved,%d2
	tst.l 56(%sp)
	jne .L138
.L80:
	pea 4096.w
	pea chunk
	pea file
	jsr 1073833316
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jne .L61
	lea chunk,%a1
	move.l %d6,%d0
	move.l %a1,%a6
	not.l %d0
.L85:
	mvz.b (%a6)+,%d1
	move.w #8,%a0
	eor.l %d1,%d0
.L84:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%a0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %a0
	jne .L84
	cmp.l #chunk+4096,%a6
	jne .L85
	move.l %d0,%d6
	not.l %d6
	tst.l 60(%sp)
	jeq .L83
	move.l %d2,%a0
.L87:
	move.b (%a1)+,(%a0)+
	cmp.l #chunk+4096,%a1
	jne .L87
	mov3q.l #1,%d0
	cmp.l %a3,%d0
	jeq .L139
	moveq #1,%d0
	lea save_valid,%a0
	subq.l #1,%d5
	add.l #4096,%d4
	move.b %d0,(%a0,%a5.l)
	tst.l %d5
	jne .L140
	addq.l #1,%a4
	move.l %a5,%d2
	jra .L95
.L92:
	subq.l #1,%d5
	tst.l %d5
	jne .L92
	addq.l #1,%a4
	move.l %a5,%d2
	jra .L141
.L137:
	moveq #1,%d0
	move.l 56(%sp),%d3
.L72:
	clr.w %d1
	move.w %a4,46(%sp)
	move.b %d0,51(%sp)
	move.w %d1,44(%sp)
	move.w %d1,48(%sp)
	move.b %d1,50(%sp)
	pea 8.w
	move.l %a2,-(%sp)
	pea file
	jsr 1073833656
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jne .L61
	move.l %d6,%d0
	move.l %a4,%a5
	addq.l #1,%d7
	addq.l #8,%d4
	not.l %d0
	move.l %a2,%a1
	lea (52,%sp),%a6
	jra .L77
.L136:
	tst.b %d3
	sne %d3
	mov3q.l #2,%d0
	mvs.b %d3,%d3
	neg.l %d3
	or.l %d0,%d3
	move.b %d3,%d0
	jra .L72
.L65:
	lea save_valid,%a0
	lea work_valid,%a3
	move.l #save_valid+319,%d0
.L67:
	clr.b (%a0)+
	clr.b (%a3)+
	cmp.l %d0,%a0
	jne .L67
	lea bindings,%a0
	clr.l %d0
	move.l %a0,%a3
.L68:
	move.l %d0,(%a3)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L68
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
.L69:
	move.l (%a2)+,(%a0)+
	cmp.l %a1,%a2
	jeq .L70
	move.l (%a2)+,(%a0)+
	cmp.l %a1,%a2
	jne .L69
	jra .L70
.L140:
	mov3q.l #4,%a3
	subq.l #1,%d5
	tst.l %d5
	jeq .L90
	jra .L130
.L139:
	moveq #1,%d1
	lea work_valid,%a0
	add.l #4096,%d4
	move.b %d1,(%a0,%a5.l)
	jra .L78
.L98:
	cmp.l 64(%sp),%d4
	jeq .L56
	mov3q.l #-1,%d6
	jra .L56
	.size	body, .-body
	.align	2
	.globl	lks_reset
	.type	lks_reset, @function
lks_reset:
	lea save_valid,%a0
	lea work_valid,%a1
.L143:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L143
	lea bindings,%a0
	clr.l %d0
.L144:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L144
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	rts
	.size	lks_reset, .-lks_reset
	.align	2
	.globl	lks_select
	.type	lks_select, @function
lks_select:
	move.l %d3,-(%sp)
	move.l initialized,%d0
	move.l %d2,-(%sp)
	move.l 12(%sp),%d1
	move.l 16(%sp),%d2
	tst.l %d0
	jeq .L172
.L150:
	moveq #15,%d3
	cmp.l %d1,%d3
	jcs .L163
	mov3q.l #3,%d0
	cmp.l %d2,%d0
	jcs .L163
	move.l %d1,%d0
	lsl.l #2,%d0
	lea kits_companion_key,%a0
	move.l %d0,%d3
	add.l %d2,%d3
	tst.l %a0
	jeq .L173
	move.l %d2,-(%sp)
	move.l %d1,-(%sp)
	jsr (%a0)
	addq.l #8,%sp
	cmp.l #254,%d0
	jhi .L164
	move.l %d0,%d2
	add.l #64,%d2
	lea bindings,%a0
	move.l %d2,(%a0,%d3.l*4)
.L155:
	cmp.l active.l,%d2
	jeq .L160
	jsr flush
	move.l %d2,active
	lea work_valid,%a0
	tst.b (%a0,%d2.l)
	jeq .L158
	moveq #12,%d3
	lsl.l %d3,%d2
	lea lk_bank,%a0
	move.l %d2,%a1
	add.l #working,%a1
.L159:
	move.b (%a1)+,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L159
.L160:
	move.l (%sp)+,%d2
	mov3q.l #1,%d0
	move.l (%sp)+,%d3
	rts
.L163:
	move.l (%sp)+,%d2
	clr.l %d0
	move.l (%sp)+,%d3
	rts
.L172:
	lea save_valid,%a0
	lea work_valid,%a1
.L151:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L151
	lea bindings,%a0
.L152:
	move.l %d0,(%a0)+
	moveq #64,%d3
	addq.l #1,%d0
	cmp.l %d0,%d3
	jne .L152
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	jra .L150
.L173:
	lea bindings,%a0
	move.l (%a0,%d3.l*4),%d2
	jra .L155
.L164:
	move.l %d3,%d2
	lea bindings,%a0
	move.l %d2,(%a0,%d3.l*4)
	jra .L155
.L158:
	lea lk_bank,%a0
.L161:
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jeq .L160
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L161
	jra .L160
	.size	lks_select, .-lks_select
	.align	2
	.globl	lks_edit
	.type	lks_edit, @function
lks_edit:
	move.l initialized,%d0
	tst.l %d0
	jeq .L183
	mvz.w #318,%d1
	cmp.l active.l,%d1
	jcs .L174
	mov3q.l #1,dirty
.L174:
	rts
.L183:
	lea save_valid,%a0
	lea work_valid,%a1
.L176:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L176
	lea bindings,%a0
.L177:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L177
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	rts
	.size	lks_edit, .-lks_edit
	.align	2
	.globl	lks_part_save
	.type	lks_part_save, @function
lks_part_save:
	move.l %d2,-(%sp)
	move.l 12(%sp),-(%sp)
	move.l 12(%sp),-(%sp)
	jsr lks_select
	addq.l #8,%sp
	tst.l %d0
	jne .L193
	move.l (%sp)+,%d2
	rts
.L193:
	jsr flush
	moveq #12,%d2
	move.l active,%d1
	move.l %d1,%d0
	lsl.l %d2,%d0
	lea lk_bank,%a0
	move.l %d0,%a1
	add.l #saved,%a1
.L186:
	move.b (%a0)+,(%a1)+
	cmp.l #lk_bank+4096,%a0
	jne .L186
	moveq #1,%d0
	lea save_valid,%a0
	move.b %d0,(%a0,%d1.l)
	move.l (%sp)+,%d2
	rts
	.size	lks_part_save, .-lks_part_save
	.align	2
	.globl	lks_part_reload
	.type	lks_part_reload, @function
lks_part_reload:
	move.l 8(%sp),-(%sp)
	move.l 8(%sp),-(%sp)
	jsr lks_select
	addq.l #8,%sp
	tst.l %d0
	jeq .L194
	move.l active,%d0
	lea save_valid,%a0
	tst.b (%a0,%d0.l)
	jeq .L196
	moveq #12,%d1
	lsl.l %d1,%d0
	lea lk_bank,%a0
	move.l %d0,%a1
	add.l #saved,%a1
.L197:
	move.b (%a1)+,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L197
.L198:
	mov3q.l #1,dirty
	jra flush
.L196:
	lea lk_bank,%a0
.L199:
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jeq .L198
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L199
	jra .L198
.L194:
	rts
	.size	lks_part_reload, .-lks_part_reload
	.align	2
	.globl	lks_part_clear
	.type	lks_part_clear, @function
lks_part_clear:
	move.l 8(%sp),-(%sp)
	move.l 8(%sp),-(%sp)
	jsr lks_select
	addq.l #8,%sp
	tst.l %d0
	jeq .L205
	lea lk_bank,%a0
.L207:
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L207
	mov3q.l #1,dirty
	jra flush
.L205:
	rts
	.size	lks_part_clear, .-lks_part_clear
	.align	2
	.globl	lks_scope_stage
	.type	lks_scope_stage, @function
lks_scope_stage:
	move.l initialized,%d0
	move.l %d2,-(%sp)
	move.l 8(%sp),%d2
	tst.l %d0
	jeq .L220
.L212:
	cmp.l #254,%d2
	jhi .L211
	moveq #15,%d1
	cmp.l 12(%sp),%d1
	jcs .L211
	mov3q.l #3,%d0
	cmp.l 16(%sp),%d0
	jcs .L211
	jsr flush
	add.l #64,%d2
	move.l 12(%sp),%d0
	lea bindings,%a0
	lsl.l #2,%d0
	add.l 16(%sp),%d0
	move.l %d2,(%a0,%d0.l*4)
.L211:
	move.l (%sp)+,%d2
	rts
.L220:
	lea save_valid,%a0
	lea work_valid,%a1
.L213:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L213
	lea bindings,%a0
.L214:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L214
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	jra .L212
	.size	lks_scope_stage, .-lks_scope_stage
	.align	2
	.globl	lks_scope_save
	.type	lks_scope_save, @function
lks_scope_save:
	move.l initialized,%d0
	lea (-32,%sp),%sp
	movem.l #7292,(%sp)
	move.l 36(%sp),%d1
	tst.l %d0
	jeq .L244
.L222:
	cmp.l #254,%d1
	jhi .L221
	moveq #15,%d5
	cmp.l 40(%sp),%d5
	jcs .L221
	mov3q.l #3,%d6
	cmp.l 44(%sp),%d6
	jcs .L221
	move.l 40(%sp),%d2
	add.l #64,%d1
	mvz.w %d1,%d0
	moveq #12,%d3
	lsl.l #2,%d2
	lea bindings,%a3
	lsl.l %d3,%d0
	move.l active,%d4
	add.l 44(%sp),%d2
	move.l %d0,%a0
	add.l #working,%a0
	move.l (%a3,%d2.l*4),%d3
	cmp.l %d4,%d3
	jeq .L245
	lea work_valid,%a4
	tst.b (%a4,%d3.l)
	jeq .L231
	move.l %d3,%d5
	moveq #12,%d6
	lsl.l %d6,%d5
	move.l %a0,%a2
	move.l %d5,%a1
	add.l #working,%a1
	move.l %a1,%d5
	add.l #4096,%d5
.L232:
	move.b (%a1)+,(%a2)+
	cmp.l %a1,%d5
	jne .L232
.L230:
	moveq #1,%d5
	move.l %d0,%a1
	move.l %a0,%d0
	add.l #saved,%a1
	add.l #4096,%d0
	move.b %d5,(%a4,%d1.l)
.L234:
	move.b (%a0)+,(%a1)+
	cmp.l %a0,%d0
	jne .L234
	moveq #1,%d6
	lea save_valid,%a0
	move.l %d1,(%a3,%d2.l*4)
	move.b %d6,(%a0,%d1.l)
	cmp.l %d4,%d3
	jne .L221
	move.l %d1,active
	clr.l dirty
.L221:
	movem.l (%sp),#7292
	lea (32,%sp),%sp
	rts
.L244:
	lea save_valid,%a0
	lea work_valid,%a1
.L223:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L223
	lea bindings,%a0
.L224:
	move.l %d0,(%a0)+
	moveq #64,%d2
	addq.l #1,%d0
	cmp.l %d0,%d2
	jne .L224
	mvz.w #319,%d3
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d3,active
	jra .L222
.L245:
	lea lk_bank,%a1
	move.l %a0,%a2
.L229:
	move.b (%a1)+,(%a2)+
	cmp.l #lk_bank+4096,%a1
	jne .L229
	moveq #1,%d5
	lea work_valid,%a4
	move.l %d0,%a1
	move.l %a0,%d0
	add.l #saved,%a1
	add.l #4096,%d0
	move.b %d5,(%a4,%d1.l)
	jra .L234
.L231:
	move.l %d0,%a2
	move.l %a0,%a1
	add.l #working+4096,%a2
.L233:
	move.b #-1,(%a1)+
	cmp.l %a1,%a2
	jeq .L230
	move.b #-1,(%a1)+
	cmp.l %a1,%a2
	jne .L233
	jra .L230
	.size	lks_scope_save, .-lks_scope_save
	.align	2
	.globl	lks_scope_clone
	.type	lks_scope_clone, @function
lks_scope_clone:
	lea (-20,%sp),%sp
	move.l initialized,%d0
	movem.l #3100,(%sp)
	move.l 24(%sp),%d3
	move.l 28(%sp),%d2
	tst.l %d0
	jeq .L274
.L247:
	cmp.l #254,%d3
	jhi .L246
	cmp.l #254,%d2
	jhi .L246
	cmp.l %d3,%d2
	jeq .L246
	jsr flush
	lea work_valid,%a2
	add.l #64,%d3
	move.b (%a2,%d3.l),%d4
	add.l #64,%d2
	tst.b %d4
	jeq .L251
	mvz.w %d3,%d1
	mvz.w %d2,%d0
	moveq #12,%d4
	lsl.l %d4,%d1
	lsl.l %d4,%d0
	move.l %d1,%a0
	add.l #working,%a0
	move.l %d0,%a1
	move.l %a0,%d1
	add.l #working,%a1
	add.l #4096,%d1
.L252:
	move.b (%a0)+,(%a1)+
	cmp.l %a0,%d1
	jne .L252
	moveq #1,%d4
.L251:
	lea save_valid,%a3
	move.b (%a3,%d3.l),%d0
	move.b %d4,(%a2,%d2.l)
	tst.b %d0
	jeq .L253
	mvz.w %d3,%d0
	mvz.w %d2,%d1
	moveq #12,%d3
	lsl.l %d3,%d0
	lsl.l %d3,%d1
	move.l %d0,%a0
	add.l #saved,%a0
	move.l %d1,%a1
	move.l %a0,%d0
	add.l #saved,%a1
	add.l #4096,%d0
.L254:
	move.b (%a0)+,(%a1)+
	cmp.l %a0,%d0
	jne .L254
	moveq #1,%d0
.L253:
	move.b %d0,(%a3,%d2.l)
	cmp.l active.l,%d2
	jeq .L275
.L246:
	movem.l (%sp),#3100
	lea (20,%sp),%sp
	rts
.L274:
	lea save_valid,%a0
	lea work_valid,%a1
.L248:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L248
	lea bindings,%a0
.L249:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L249
	mvz.w #319,%d4
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d4,active
	jra .L247
.L275:
	tst.b %d4
	jeq .L255
	mvz.w %d2,%d0
	moveq #12,%d4
	lea lk_bank,%a0
	lsl.l %d4,%d0
	move.l %d0,%a1
	add.l #working,%a1
.L256:
	move.b (%a1)+,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jeq .L246
	move.b (%a1)+,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L256
	jra .L246
.L255:
	lea lk_bank,%a0
.L257:
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jeq .L246
	move.b #-1,(%a0)+
	cmp.l #lk_bank+4096,%a0
	jne .L257
	jra .L246
	.size	lks_scope_clone, .-lks_scope_clone
	.align	2
	.globl	lks_scope_reload
	.type	lks_scope_reload, @function
lks_scope_reload:
	lea (-12,%sp),%sp
	move.l initialized,%d0
	movem.l #28,(%sp)
	move.l 16(%sp),%d4
	move.l 20(%sp),%d2
	move.l 24(%sp),%d3
	tst.l %d0
	jeq .L285
.L277:
	cmp.l #254,%d4
	jhi .L280
	moveq #15,%d1
	cmp.l %d2,%d1
	jcs .L280
	mov3q.l #3,%d0
	cmp.l %d3,%d0
	jcs .L280
	jsr flush
	add.l #64,%d4
	move.l %d2,%d0
	lsl.l #2,%d0
	lea bindings,%a0
	add.l %d3,%d0
	move.l %d4,(%a0,%d0.l*4)
.L280:
	move.l %d3,20(%sp)
	move.l %d2,16(%sp)
	movem.l (%sp),#28
	lea (12,%sp),%sp
	jra lks_part_reload
.L285:
	lea save_valid,%a0
	lea work_valid,%a1
.L278:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L278
	lea bindings,%a0
.L279:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L279
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	jra .L277
	.size	lks_scope_reload, .-lks_scope_reload
	.align	2
	.globl	lks_encode
	.type	lks_encode, @function
lks_encode:
	lea (-48,%sp),%sp
	move.l initialized,%d0
	movem.l #31996,(%sp)
	move.l 52(%sp),%a4
	lea save_valid,%a5
	tst.l %d0
	jeq .L323
	jsr flush
	move.w #272,%a3
	lea work_valid,%a2
	lea save_valid,%a1
	move.l %a2,%a0
.L291:
	move.b (%a0)+,%d3
	move.b (%a1)+,%d1
	tst.b %d3
	sne %d0
	tst.b %d1
	sne %d2
	or.l %d3,%d1
	mvs.b %d0,%d0
	mvs.b %d2,%d2
	tst.b %d1
	jeq .L290
	neg.l %d0
	sub.l %d2,%d0
	mvz.w %d0,%d0
	moveq #12,%d6
	lsl.l %d6,%d0
	lea 8(%a3,%d0.l),%a3
.L290:
	cmp.l #work_valid+319,%a0
	jne .L291
	tst.l %a4
	jeq .L286
	cmp.l 56(%sp),%a3
	jhi .L286
	lea (16,%a4),%a6
	move.l #1280004913,(%a4)
	mov3q.l #1,4(%a4)
	move.l %a3,8(%a4)
	lea bindings,%a1
	move.l %a6,%a0
.L293:
	moveq #24,%d1
	addq.l #4,%a0
	move.l (%a1)+,%d0
	move.l %d0,%d3
	lsr.l %d1,%d3
	move.l %d0,%d1
	move.l %d0,%d2
	clr.w %d1
	swap %d1
	lsr.l #8,%d2
	move.b %d3,-4(%a0)
	move.b %d0,-1(%a0)
	move.b %d2,-2(%a0)
	move.b %d1,-3(%a0)
	cmp.l #bindings+256,%a1
	jne .L293
	mvz.w #272,%d3
	move.l #saved,%d5
	clr.l %d2
	move.l #saved+4096,%d0
	move.l #working,%d4
	move.l #working+4096,%d1
.L299:
	tst.b (%a2)+
	jne .L294
	tst.b (%a5,%d2.l)
	jeq .L295
.L294:
	lea (%a4,%d3.l),%a0
	move.w %d2,2(%a0)
	clr.w (%a0)
	lea 4(%a4,%d3.l),%a0
	move.l %d3,%a1
	addq.l #8,%a1
	tst.b (%a5,%d2.l)
	sne %d6
	tst.b -1(%a2)
	sne %d7
	clr.w (%a0)
	move.b %d6,47(%sp)
	clr.b %d6
	mvs.b %d7,%d7
	neg.l %d7
	move.b %d6,2(%a0)
	mvs.b 47(%sp),%d6
	neg.l %d6
	add.l %d6,%d6
	or.l %d7,%d6
	move.b %d6,3(%a0)
	tst.b -1(%a2)
	jne .L324
	move.l %a1,%d3
	tst.b (%a5,%d2.l)
	jne .L325
.L295:
	addq.l #1,%d2
	add.l #4096,%d5
	add.l #4096,%d0
	add.l #4096,%d4
	add.l #4096,%d1
	cmp.l #work_valid+319,%a2
	jne .L299
.L326:
	moveq #16,%d0
	cmp.l %a3,%d0
	jeq .L304
	lea (%a4,%a3.l),%a1
	mov3q.l #-1,%d1
.L302:
	mvz.b (%a6)+,%d0
	move.w #8,%a0
	eor.l %d0,%d1
.L301:
	mov3q.l #1,%d0
	and.l %d1,%d0
	lsr.l #1,%d1
	subq.l #1,%a0
	neg.l %d0
	and.l #-306674912,%d0
	eor.l %d0,%d1
	tst.l %a0
	jne .L301
	cmp.l %a6,%a1
	jne .L302
	not.l %d1
	move.l %d1,%d2
	moveq #24,%d4
	move.b %d1,%d3
	clr.w %d2
	swap %d2
	move.l %d1,%d0
	lsr.l %d4,%d1
	lsr.l #8,%d0
	move.b %d1,12(%a4)
	move.b %d0,14(%a4)
	move.b %d3,15(%a4)
	move.b %d2,13(%a4)
.L286:
	move.l %a3,%d0
	movem.l (%sp),#31996
	lea (48,%sp),%sp
	rts
.L325:
	lea (%a4,%d3.l),%a1
	move.l %d5,%a0
.L298:
	move.b (%a0)+,(%a1)+
	cmp.l %a0,%d0
	jne .L298
	add.l #4096,%d3
	addq.l #1,%d2
	add.l #4096,%d5
	add.l #4096,%d0
	add.l #4096,%d4
	add.l #4096,%d1
	cmp.l #work_valid+319,%a2
	jne .L299
	jra .L326
.L324:
	add.l %a4,%a1
	move.l %d4,%a0
.L297:
	move.b (%a0)+,(%a1)+
	cmp.l %d1,%a0
	jne .L297
	add.l #4104,%d3
	tst.b (%a5,%d2.l)
	jeq .L295
	jra .L325
.L323:
	move.l %a5,%a0
	lea work_valid,%a1
.L288:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L288
	lea bindings,%a0
.L289:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L289
	mvz.w #319,%d4
	clr.l dirty
	mov3q.l #1,initialized
	lea work_valid,%a2
	move.l %d4,active
	jsr flush
	move.w #272,%a3
	lea save_valid,%a1
	move.l %a2,%a0
	jra .L291
.L304:
	clr.b %d3
	clr.b %d0
	clr.b %d2
	clr.b %d1
	move.b %d3,15(%a4)
	move.b %d0,14(%a4)
	move.b %d2,13(%a4)
	move.b %d1,12(%a4)
	jra .L286
	.size	lks_encode, .-lks_encode
	.align	2
	.globl	lks_decode
	.type	lks_decode, @function
lks_decode:
	lea (-36,%sp),%sp
	move.l 40(%sp),%a0
	movem.l #7420,(%sp)
	move.l 44(%sp),%a1
	tst.l %a0
	jeq .L348
	cmp.l #271,%a1
	jls .L348
	move.l #1280004913,%d0
	cmp.l (%a0),%d0
	jeq .L369
.L348:
	clr.l %d0
.L327:
	movem.l (%sp),#7420
	lea (36,%sp),%sp
	rts
.L369:
	mov3q.l #1,%d1
	cmp.l 4(%a0),%d1
	jne .L348
	cmp.l 8(%a0),%a1
	jne .L348
	move.l 12(%a0),%d3
	mov3q.l #-1,%d2
	lea (16,%a0),%a4
	lea (%a1,%a0.l),%a3
	move.l %a4,%a2
.L330:
	mvz.b (%a2)+,%d1
	moveq #8,%d0
	eor.l %d1,%d2
.L329:
	mov3q.l #1,%d1
	and.l %d2,%d1
	lsr.l #1,%d2
	subq.l #1,%d0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d2
	tst.l %d0
	jne .L329
	cmp.l %a2,%a3
	jne .L330
	not.l %d2
	cmp.l %d3,%d2
	jne .L327
	move.l %a0,%d1
	move.l %a4,%a2
	add.l #272,%d1
.L331:
	mvz.w #318,%d2
	cmp.l (%a2)+,%d2
	jcs .L327
	cmp.l %d1,%a2
	jne .L331
	cmp.l #272,%a1
	jeq .L332
	mvz.w #272,%d2
	sub.l %a3,%a3
	clr.l %d4
.L334:
	move.l %a1,%a2
	mov3q.l #7,%d3
	sub.l %d2,%a2
	cmp.l %a2,%d3
	jcc .L327
	move.l (%a0,%d2.l),%d5
	move.l 4(%a0,%d2.l),%d3
	move.l %d3,%d1
	lsr.l #1,%d1
	cmp.l #318,%d5
	jhi .L327
	mov3q.l #1,%d7
	mov3q.l #1,%d6
	and.l %d3,%d6
	and.l %d7,%d1
	subq.l #1,%d3
	mov3q.l #2,%d7
	cmp.l %d3,%d7
	jcs .L327
	tst.l %a3
	jeq .L333
	cmp.l %d5,%d4
	jcc .L327
.L333:
	add.l %d6,%d1
	moveq #12,%d3
	addq.l #1,%a3
	lsl.l %d3,%d1
	move.l %d5,%d4
	addq.l #8,%d1
	add.l %d1,%d2
	cmp.l %a2,%d1
	jhi .L327
	cmp.l %a1,%d2
	jcs .L334
.L332:
	move.l #save_valid,%d2
	move.l #work_valid,%d1
	move.l %d2,%a2
	move.l %d1,%a3
	move.l #save_valid+319,%d3
.L335:
	clr.b (%a2)+
	clr.b (%a3)+
	cmp.l %d3,%a2
	jne .L335
	lea bindings,%a2
	move.l %a2,%a3
.L336:
	move.l %d0,(%a3)+
	moveq #64,%d5
	addq.l #1,%d0
	cmp.l %d0,%d5
	jne .L336
	mvz.w #319,%d6
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d6,active
.L337:
	move.l (%a4)+,(%a2)+
	cmp.l #bindings+256,%a2
	jne .L337
	mvz.w #272,%d3
	lea (4104,%a0),%a4
.L341:
	cmp.l %d3,%a1
	jls .L370
	move.l 4(%a0,%d3.l),%d6
	move.l (%a0,%d3.l),%d4
	move.l %d3,%a2
	addq.l #8,%a2
	btst #0,%d6
	jne .L371
	move.l %a2,%d3
.L339:
	btst #1,%d6
	jeq .L341
	move.l %d4,%d5
	moveq #12,%d6
	lsl.l %d6,%d5
	move.l %a0,%d0
	add.l #4096,%d0
	lea (%a0,%d3.l),%a2
	add.l %d3,%d0
	move.l %d5,%a3
	add.l #saved,%a3
.L342:
	move.b (%a2)+,(%a3)+
	cmp.l %d0,%a2
	jne .L342
	moveq #1,%d7
	move.l %d2,%a2
	add.l #4096,%d3
	move.b %d7,(%a2,%d4.l)
	jra .L341
.L371:
	move.l %d4,%d7
	moveq #12,%d5
	lsl.l %d5,%d7
	move.l %a4,%d0
	add.l %a0,%a2
	add.l %d3,%d0
	move.l %d7,%a3
	add.l #working,%a3
.L340:
	move.b (%a2)+,(%a3)+
	cmp.l %a2,%d0
	jne .L340
	moveq #1,%d7
	move.l %d1,%a2
	add.l #4104,%d3
	move.b %d7,(%a2,%d4.l)
	jra .L339
.L370:
	movem.l (%sp),#7420
	mov3q.l #1,%d0
	lea (36,%sp),%sp
	rts
	.size	lks_decode, .-lks_decode
	.align	2
	.globl	lks_scope_clip
	.type	lks_scope_clip, @function
lks_scope_clip:
	move.l %a2,-(%sp)
	move.l %d2,-(%sp)
	move.l 12(%sp),%d2
	cmp.l #254,%d2
	jhi .L372
	move.l initialized,%d0
	tst.l %d0
	jeq .L374
	move.l active,%a2
	add.l #64,%d2
	jsr flush
	cmp.l %d2,%a2
	jne .L391
	lea work_valid,%a0
	tst.b (%a0,%d2.l)
	jeq .L391
	mvz.w %d2,%d2
	moveq #12,%d1
	lea kit_clip,%a1
	lsl.l %d1,%d2
	move.l %d2,%a0
	add.l #working,%a0
.L379:
	move.b (%a0)+,(%a1)+
	cmp.l #kit_clip+4096,%a1
	jne .L379
.L382:
	mvz.w #319,%d0
	mov3q.l #1,kit_clip_valid
	move.l %d0,undo_key
.L372:
	move.l (%sp)+,%d2
	move.l (%sp)+,%a2
	rts
.L374:
	lea save_valid,%a2
	move.l %a2,%a0
	lea work_valid,%a1
.L377:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L377
	lea bindings,%a0
.L378:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L378
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	add.l #64,%d2
	move.l %d0,active
	jsr flush
	tst.b (%a2,%d2.l)
	jeq .L383
.L396:
	mvz.w %d2,%d2
	moveq #12,%d1
	lea kit_clip,%a1
	lsl.l %d1,%d2
	move.l %d2,%a0
	add.l #saved,%a0
.L381:
	move.b (%a0)+,(%a1)+
	cmp.l #kit_clip+4096,%a1
	jeq .L382
	move.b (%a0)+,(%a1)+
	cmp.l #kit_clip+4096,%a1
	jne .L381
	jra .L382
.L391:
	lea save_valid,%a2
	tst.b (%a2,%d2.l)
	jne .L396
.L383:
	lea kit_clip,%a0
.L380:
	mov3q.l #-1,(%a0)+
	cmp.l #kit_clip+4096,%a0
	jeq .L382
	mov3q.l #-1,(%a0)+
	cmp.l #kit_clip+4096,%a0
	jne .L380
	jra .L382
	.size	lks_scope_clip, .-lks_scope_clip
	.align	2
	.globl	lks_scope_edit
	.type	lks_scope_edit, @function
lks_scope_edit:
	lea (-28,%sp),%sp
	movem.l #7228,(%sp)
	move.l 32(%sp),%a4
	move.l 36(%sp),%d3
	cmp.l #254,%a4
	jhi .L397
	move.l %d3,%d0
	mov3q.l #1,%d1
	subq.l #1,%d0
	cmp.l %d0,%d1
	jcs .L397
	cmp.l %d3,%d1
	jeq .L425
	move.l initialized,%d0
	tst.l %d0
	jeq .L402
.L427:
	move.l active,%d2
	jsr flush
	lea save_valid,%a3
	lea work_valid,%a2
	move.l %a4,%d1
	add.l #64,%d1
	move.l %d1,undo_key
	mvz.b (%a2,%d1.l),%d0
	mvz.b (%a3,%d1.l),%d4
	move.l %d0,undo_work_valid
	move.l %d4,undo_saved_valid
	tst.l %d0
	jeq .L410
.L406:
	mvz.w %d1,%d0
	moveq #12,%d5
	lea undo_work,%a0
	lsl.l %d5,%d0
	move.l %d0,%a1
	add.l #working,%a1
.L409:
	move.b (%a1)+,(%a0)+
	cmp.l #undo_work+4096,%a0
	jne .L409
.L410:
	tst.l %d4
	jne .L407
.L408:
	subq.l #1,%d3
	tst.l %d3
	jeq .L411
	clr.b %d0
	move.b %d0,(%a3,%d1.l)
	move.b %d0,(%a2,%d1.l)
	cmp.l %d1,%d2
	jeq .L426
.L397:
	movem.l (%sp),#7228
	lea (28,%sp),%sp
	rts
.L407:
	mvz.w %d1,%d0
	moveq #12,%d4
	lea undo_saved,%a0
	lsl.l %d4,%d0
	move.l %d0,%a1
	add.l #saved,%a1
.L413:
	move.b (%a1)+,(%a0)+
	cmp.l #undo_saved+4096,%a0
	jeq .L408
	move.b (%a1)+,(%a0)+
	cmp.l #undo_saved+4096,%a0
	jne .L413
	jra .L408
.L425:
	tst.l kit_clip_valid
	jeq .L397
	move.l initialized,%d0
	tst.l %d0
	jne .L427
.L402:
	lea save_valid,%a3
	lea work_valid,%a2
	move.l %a3,%a0
	move.l %a2,%a1
.L404:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L404
	lea bindings,%a0
.L405:
	move.l %d0,(%a0)+
	moveq #64,%d4
	addq.l #1,%d0
	cmp.l %d0,%d4
	jne .L405
	mvz.w #319,%d2
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d2,active
	jsr flush
	move.l %a4,%d1
	add.l #64,%d1
	move.l %d1,undo_key
	mvz.b (%a2,%d1.l),%d0
	mvz.b (%a3,%d1.l),%d4
	move.l %d0,undo_work_valid
	move.l %d4,undo_saved_valid
	tst.l %d0
	jne .L406
	jra .L410
.L426:
	movem.l (%sp),#7228
	move.l %d1,32(%sp)
	lea (28,%sp),%sp
	jra (refresh_active.part.0)
.L411:
	mvz.w %d1,%d0
	moveq #12,%d5
	lea kit_clip,%a0
	move.l %a0,%a1
	lsl.l %d5,%d0
	move.l %d0,%a4
	add.l #working,%a4
.L414:
	move.b (%a1)+,(%a4)+
	cmp.l #kit_clip+4096,%a1
	jne .L414
	move.l %d0,%a1
	add.l #saved,%a1
.L415:
	move.b (%a0)+,(%a1)+
	cmp.l #kit_clip+4096,%a0
	jne .L415
	moveq #1,%d0
	move.b %d0,(%a3,%d1.l)
	move.b %d0,(%a2,%d1.l)
	cmp.l %d1,%d2
	jne .L397
	jra .L426
	.size	lks_scope_edit, .-lks_scope_edit
	.align	2
	.globl	lks_scope_undo
	.type	lks_scope_undo, @function
lks_scope_undo:
	lea (-12,%sp),%sp
	movem.l #3076,(%sp)
	move.l 16(%sp),%d2
	cmp.l #254,%d2
	jhi .L428
	add.l #64,%d2
	cmp.l undo_key.l,%d2
	jeq .L436
.L428:
	movem.l (%sp),#3076
	lea (12,%sp),%sp
	rts
.L436:
	jsr flush
	mvz.w %d2,%d0
	lea undo_work,%a3
	moveq #12,%d1
	lsl.l %d1,%d0
	lea undo_saved,%a0
	move.l %d0,%a2
	move.l %d0,%a1
	add.l #working,%a2
	add.l #saved,%a1
.L432:
	move.l (%a2),%d0
	move.l (%a3),(%a2)+
	move.l %d0,(%a3)+
	move.l (%a1),%d0
	move.l (%a0),(%a1)+
	move.l %d0,(%a0)+
	cmp.l #undo_saved+4096,%a0
	jne .L432
	lea work_valid,%a1
	lea save_valid,%a0
	mvz.b (%a1,%d2.l),%d1
	mvz.b (%a0,%d2.l),%d0
	lea undo_work_valid+3,%a2
	move.b (%a2),(%a1,%d2.l)
	lea undo_saved_valid+3,%a1
	move.b (%a1),(%a0,%d2.l)
	move.l %d1,undo_work_valid
	move.l %d0,undo_saved_valid
	cmp.l active.l,%d2
	jne .L428
	move.l %d2,16(%sp)
	movem.l (%sp),#3076
	lea (12,%sp),%sp
	jra (refresh_active.part.0)
	.size	lks_scope_undo, .-lks_scope_undo
	.section	.rodata.str1.1
.LC2:
	.string	"w"
	.text
	.align	2
	.globl	lks_file_save
	.type	lks_file_save, @function
lks_file_save:
	lea (-52,%sp),%sp
	movem.l #31996,(%sp)
	tst.l protected_file
	jne .L441
	tst.l backup_pending
	jeq .L440
	jsr recovery_backup
	tst.l %d0
	jeq .L441
	clr.l backup_pending
.L440:
	pea .LC0
	jsr path
	addq.l #4,%sp
	tst.l %d0
	jne .L484
.L441:
	clr.l %d7
	move.l %d7,%d0
	movem.l (%sp),#31996
	lea (52,%sp),%sp
	rts
.L484:
	clr.l -(%sp)
	clr.l -(%sp)
	jsr lks_encode
	lea bound,%a2
	addq.l #8,%sp
	lea bindings,%a1
	move.l %d0,%a5
	move.l %a2,%a0
.L442:
	moveq #24,%d1
	addq.l #4,%a0
	move.l (%a1)+,%d0
	move.l %d0,%d3
	lsr.l %d1,%d3
	move.l %d0,%d1
	move.l %d0,%d2
	clr.w %d1
	swap %d1
	lsr.l #8,%d2
	move.b %d3,-4(%a0)
	move.b %d0,-1(%a0)
	move.b %d2,-2(%a0)
	move.b %d1,-3(%a0)
	cmp.l #bindings+256,%a1
	jne .L442
	lea bound+256,%a0
	mov3q.l #-1,%d1
.L444:
	mvz.b (%a2)+,%d0
	moveq #8,%d7
	eor.l %d0,%d1
.L443:
	mov3q.l #1,%d0
	and.l %d1,%d0
	lsr.l #1,%d1
	subq.l #1,%d7
	neg.l %d0
	and.l #-306674912,%d0
	eor.l %d0,%d1
	tst.l %d7
	jne .L443
	cmp.l %a0,%a2
	jne .L444
	move.l %d1,%d6
	move.l #saved,%d3
	not.l %d6
	clr.l %d5
	move.l #working,%d2
	lea work_valid,%a4
	lea save_valid,%a3
	lea (52,%sp),%a6
.L456:
	move.b (%a4,%d5.l),%d4
	tst.b (%a3,%d5.l)
	jeq .L445
	tst.b %d4
	sne %d4
	clr.w %d1
	mov3q.l #2,%d0
	move.w %d5,46(%sp)
	lea (44,%sp),%a1
	mvs.b %d4,%d4
	move.w %d1,44(%sp)
	move.w %d1,48(%sp)
	move.b %d1,50(%sp)
	neg.l %d4
	or.l %d4,%d0
	move.b %d0,51(%sp)
	move.l %d0,%a2
	move.l %d6,%d0
	not.l %d0
.L449:
	mvz.b (%a1)+,%d1
	move.w #8,%a0
	eor.l %d1,%d0
.L448:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%a0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %a0
	jne .L448
	cmp.l %a6,%a1
	jne .L449
	tst.l %d4
	jne .L481
	add.l #4096,%d2
.L450:
	move.l %d3,%a1
	add.l #4096,%d3
.L455:
	mvz.b (%a1)+,%d1
	move.w #8,%a0
	eor.l %d1,%d0
.L454:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%a0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %a0
	jne .L454
	cmp.l %d3,%a1
	jne .L455
	move.l %d0,%d6
	addq.l #1,%d5
	not.l %d6
	cmp.l #319,%d5
	jne .L456
.L487:
	pea 4096.w
	move.l #1280004913,%d0
	pea file+24
	pea .LC2
	pea pathname
	pea file
	move.l %d0,header
	mov3q.l #1,header+4
	move.l %a5,header+8
	move.l %d6,header+12
	jsr 1073834084
	lea (20,%sp),%sp
	tst.l %d0
	jlt .L441
	pea 16.w
	pea header
	pea file
	jsr 1073833656
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jeq .L485
	pea file
	jsr 1073833852
	addq.l #4,%sp
.L488:
	move.l %d7,%d0
	movem.l (%sp),#31996
	lea (52,%sp),%sp
	rts
.L445:
	tst.b %d4
	jeq .L486
	moveq #1,%d0
	clr.w %d1
	move.w %d5,46(%sp)
	mov3q.l #1,%d4
	mov3q.l #1,%a2
	lea (44,%sp),%a1
	move.b %d0,51(%sp)
	move.l %d6,%d0
	not.l %d0
	move.w %d1,44(%sp)
	move.w %d1,48(%sp)
	move.b %d1,50(%sp)
	jra .L449
.L481:
	move.l %d2,%a1
	add.l #4096,%d2
.L452:
	mvz.b (%a1)+,%d1
	move.w #8,%a0
	eor.l %d1,%d0
.L451:
	mov3q.l #1,%d1
	and.l %d0,%d1
	lsr.l #1,%d0
	subq.l #1,%a0
	neg.l %d1
	and.l #-306674912,%d1
	eor.l %d1,%d0
	tst.l %a0
	jne .L451
	cmp.l %d2,%a1
	jne .L452
	move.l %d0,%d6
	move.l %a2,%d1
	not.l %d6
	btst #1,%d1
	jne .L450
	add.l #4096,%d3
	addq.l #1,%d5
	cmp.l #319,%d5
	jne .L456
	jra .L487
.L486:
	add.l #4096,%d2
	add.l #4096,%d3
	addq.l #1,%d5
	cmp.l #319,%d5
	jne .L456
	jra .L487
.L485:
	move.l %a5,-(%sp)
	clr.l -(%sp)
	mov3q.l #1,-(%sp)
	jsr body
	lea (12,%sp),%sp
	pea file
	cmp.l %d0,%d6
	seq %d7
	jsr 1073833852
	addq.l #4,%sp
	mvs.b %d7,%d7
	neg.l %d7
	jra .L488
	.size	lks_file_save, .-lks_file_save
	.section	.rodata.str1.1
.LC3:
	.string	"r"
	.text
	.align	2
	.globl	lks_file_load
	.type	lks_file_load, @function
lks_file_load:
	lea (-28,%sp),%sp
	movem.l #7196,(%sp)
	pea .LC0
	clr.l backup_pending
	jsr path
	addq.l #4,%sp
	move.l %d0,%d2
	tst.l %d0
	jeq .L491
	pea 4096.w
	move.l #1073834084,%a2
	pea file+24
	pea .LC3
	pea pathname
	pea file
	jsr (%a2)
	lea (20,%sp),%sp
	tst.l %d0
	jlt .L507
	pea 16.w
	move.l #1073833316,%a3
	pea header
	pea file
	jsr (%a3)
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jeq .L496
.L498:
	pea file
	jsr 1073833852
	addq.l #4,%sp
.L497:
	mov3q.l #1,protected_file
.L491:
	clr.l %d2
	move.l %d2,%d0
	movem.l (%sp),#7196
	lea (28,%sp),%sp
	rts
.L496:
	move.l #1280004913,%a0
	cmp.l header.l,%a0
	jne .L498
	move.l header+4,%d3
	mov3q.l #1,%d0
	cmp.l %d3,%d0
	jne .L498
	move.l header+8,%d4
	move.l %d4,%d0
	add.l #-272,%d0
	cmp.l #2615800,%d0
	jhi .L498
	move.l %d4,-(%sp)
	clr.l -(%sp)
	clr.l -(%sp)
	lea header+12,%a0
	lea body,%a4
	move.l (%a0),36(%sp)
	jsr (%a4)
	pea file
	move.l %d0,%d2
	jsr 1073833852
	lea (16,%sp),%sp
	cmp.l 24(%sp),%d2
	jne .L497
	pea 4096.w
	pea file+24
	pea .LC3
	pea pathname
	pea file
	jsr (%a2)
	lea (20,%sp),%sp
	tst.l %d0
	jlt .L491
	pea 16.w
	pea header
	pea file
	jsr (%a3)
	lea (12,%sp),%sp
	subq.l #1,%d0
	tst.l %d0
	jeq .L508
	pea file
	jsr 1073833852
	clr.l %d2
	move.l %d3,protected_file
	addq.l #4,%sp
.L509:
	move.l %d2,%d0
	movem.l (%sp),#7196
	lea (28,%sp),%sp
	rts
.L507:
	lea save_valid,%a0
	lea work_valid,%a1
	move.l #save_valid+319,%d1
.L493:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l %d1,%a0
	jne .L493
	lea bindings,%a0
	clr.l %d1
.L494:
	move.l %d1,(%a0)+
	moveq #64,%d0
	addq.l #1,%d1
	cmp.l %d1,%d0
	jne .L494
	move.l %d2,%d0
	movem.l (%sp),#7196
	mvz.w #319,%d1
	clr.l dirty
	mov3q.l #1,initialized
	clr.l protected_file
	move.l %d1,active
	lea (28,%sp),%sp
	rts
.L508:
	move.l %d4,-(%sp)
	mov3q.l #1,-(%sp)
	clr.l -(%sp)
	jsr (%a4)
	lea (12,%sp),%sp
	pea file
	cmp.l %d0,%d2
	sne %d3
	seq %d2
	jsr 1073833852
	addq.l #4,%sp
	mvs.b %d3,%d3
	mvs.b %d2,%d2
	neg.l %d3
	move.l %d3,protected_file
	neg.l %d2
	jra .L509
	.size	lks_file_load, .-lks_file_load
	.align	2
	.globl	lks_file_new
	.type	lks_file_new, @function
lks_file_new:
	clr.l backup_pending
	clr.l protected_file
	lea save_valid,%a0
	lea work_valid,%a1
.L511:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L511
	lea bindings,%a0
	clr.l %d0
.L512:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L512
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	rts
	.size	lks_file_new, .-lks_file_new
	.align	2
	.globl	lks_file_answer
	.type	lks_file_answer, @function
lks_file_answer:
	move.l 4(%sp),%d0
	mov3q.l #1,%d1
	subq.l #1,%d0
	cmp.l %d0,%d1
	jcc .L525
	rts
.L525:
	mov3q.l #2,%d1
	cmp.l 4(%sp),%d1
	seq %d0
	clr.l protected_file
	lea save_valid,%a0
	lea work_valid,%a1
	mvs.b %d0,%d0
	neg.l %d0
	move.l %d0,backup_pending
.L519:
	clr.b (%a0)+
	clr.b (%a1)+
	cmp.l #save_valid+319,%a0
	jne .L519
	lea bindings,%a0
	clr.l %d0
.L520:
	move.l %d0,(%a0)+
	moveq #64,%d1
	addq.l #1,%d0
	cmp.l %d0,%d1
	jne .L520
	mvz.w #319,%d0
	clr.l dirty
	mov3q.l #1,initialized
	move.l %d0,active
	rts
	.size	lks_file_answer, .-lks_file_answer
	.section	.rodata.str1.1
.LC4:
	.string	"locks.strd"
	.text
	.align	2
	.globl	lks_file_snapshot
	.type	lks_file_snapshot, @function
lks_file_snapshot:
	link.w %fp,#-1036
	movem.l #3076,(%sp)
	move.l protected_file,%d2
	tst.l %d2
	jne .L530
	tst.l 8(%fp)
	jeq .L536
	move.l #.LC4,%d0
.L529:
	move.l %d0,-(%sp)
	lea path,%a3
	jsr (%a3)
	addq.l #4,%sp
	tst.l %d0
	jeq .L530
	lea pathname,%a2
	move.b (%a2),%d1
	jeq .L537
	lea (-1024,%fp),%a0
	clr.l %d0
.L532:
	move.b %d1,(%a0)+
	addq.l #1,%d0
	move.b (%a2,%d0.l),%d1
	jeq .L531
	cmp.l #511,%d0
	jne .L532
.L531:
	clr.b %d1
	add.l %fp,%d0
	move.l %d0,%a0
	move.b %d1,-1024(%a0)
	tst.l 8(%fp)
	jeq .L538
	move.l #.LC0,%d0
.L533:
	move.l %d0,-(%sp)
	jsr (%a3)
	addq.l #4,%sp
	tst.l %d0
	jeq .L530
	move.b (%a2),%d0
	move.l %fp,%d1
	add.l #-512,%d1
	move.l %d1,%a0
	tst.b %d0
	jeq .L534
.L535:
	move.b %d0,(%a0)+
	addq.l #1,%d2
	move.b (%a2,%d2.l),%d0
	jeq .L534
	cmp.l #511,%d2
	jne .L535
.L534:
	clr.b %d0
	lea (%fp,%d2.l),%a0
	move.b %d0,-512(%a0)
	clr.l -(%sp)
	pea -1024(%fp)
	move.l %d1,-(%sp)
	jsr 1073832840
	lea (12,%sp),%sp
	movem.l -1036(%fp),#3076
	not.l %d0
	add.l %d0,%d0
	subx.l %d0,%d0
	neg.l %d0
	unlk %fp
	rts
.L530:
	movem.l -1036(%fp),#3076
	clr.l %d0
	unlk %fp
	rts
.L536:
	move.l #.LC0,%d0
	jra .L529
.L538:
	move.l #.LC4,%d0
	jra .L533
.L537:
	clr.l %d0
	jra .L531
	.size	lks_file_snapshot, .-lks_file_snapshot
	.section	.data,"aw"
	.align	2
	.type	backup_pending, @object
	.size	backup_pending, 4
backup_pending:
	.zero	4
	.align	2
	.type	protected_file, @object
	.size	protected_file, 4
protected_file:
	.zero	4
	.local	pathname
	.comm	pathname,512,1
	.local	bound
	.comm	bound,256,1
	.local	header
	.comm	header,16,4
	.local	chunk
	.comm	chunk,4096,4
	.local	file
	.comm	file,4120,1
	.local	undo_saved_valid
	.comm	undo_saved_valid,4,2
	.local	undo_work_valid
	.comm	undo_work_valid,4,2
	.data
	.align	2
	.type	undo_key, @object
	.size	undo_key, 4
undo_key:
	.long	319
	.section	.data
	.align	2
	.type	kit_clip_valid, @object
	.size	kit_clip_valid, 4
kit_clip_valid:
	.zero	4
	.local	undo_saved
	.comm	undo_saved,4096,4
	.local	undo_work
	.comm	undo_work,4096,4
	.local	kit_clip
	.comm	kit_clip,4096,4
	.align	2
	.type	initialized, @object
	.size	initialized, 4
initialized:
	.zero	4
	.local	dirty
	.comm	dirty,4,2
	.data
	.align	2
	.type	active, @object
	.size	active, 4
active:
	.long	319
	.local	bindings
	.comm	bindings,256,4
	.local	save_valid
	.comm	save_valid,319,4
	.local	work_valid
	.comm	work_valid,319,4
	.local	saved
	.comm	saved,1306624,4
	.local	working
	.comm	working,1306624,4
	.weak	kits_companion_key
	.ident	"GCC: (crosstool-NG UNKNOWN) 14.2.0"
