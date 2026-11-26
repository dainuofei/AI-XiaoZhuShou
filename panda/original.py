"""Original opening animations, translated from the V1.0 Scratch project."""


# Stage · END BOOT FINE
def script_000(rt, actor, args):
    rt.backdrop('背景-ai')
    yield from ()


# Stage · Num 2
def script_001(rt, actor, args):
    rt.backdrop('bedroom2')
    yield from ()


# Stage · flag
def script_002(rt, actor, args):
    rt.backdrop('bedroom1')
    yield from ()


# 数字左侧 · flag
def script_006(rt, actor, args):
    actor.visible = False
    yield from ()


# 加 · flag
def script_010(rt, actor, args):
    actor.visible = False
    yield from ()


# 数字右侧 · flag
def script_014(rt, actor, args):
    actor.visible = False
    yield from ()


# Clock Face · flag
def script_017(rt, actor, args):
    actor.visible = False
    yield from ()


# Clock Face · flag
def script_018(rt, actor, args):
    actor.visible = False
    yield from ()


# 等于 · flag
def script_021(rt, actor, args):
    actor.visible = False
    yield from ()


# 答对啦 · flag
def script_028(rt, actor, args):
    actor.visible = False
    yield from ()


# Minutes · flag
def script_030(rt, actor, args):
    rt.move(actor, 0, 0)
    actor.direction = rt.num((rt.num(rt.date_part('minute')) * rt.num(6)))
    yield from ()


# Minutes · flag
def script_033(rt, actor, args):
    actor.visible = False
    yield from ()


# Hours · flag
def script_035(rt, actor, args):
    rt.move(actor, 0, 0)
    actor.direction = rt.num((rt.num(rt.date_part('hour')) * rt.num(30)))
    yield from ()


# Hours · flag
def script_038(rt, actor, args):
    actor.visible = False
    yield from ()


# 按钮-添加备忘 · flag
def script_042(rt, actor, args):
    actor.visible = False
    yield from ()


# 按钮-增加困难 · flag
def script_046(rt, actor, args):
    actor.visible = False
    yield from ()


# 按钮-增加地点 · flag
def script_050(rt, actor, args):
    actor.visible = False
    yield from ()


# 按钮-再讲一个 · flag
def script_054(rt, actor, args):
    actor.visible = False
    yield from ()


# 再也忘不了 · flag
def script_058(rt, actor, args):
    actor.visible = False
    yield from ()


# 再也忘不了 · END BOOT FINE
def script_059(rt, actor, args):
    actor.visible = True
    yield from ()


# 再也忘不了 · flag
def script_060(rt, actor, args):
    actor.visible = False
    yield from ()


# 试试谁最强 · END BOOT FINE
def script_064(rt, actor, args):
    actor.visible = True
    yield from ()


# 试试谁最强 · flag
def script_065(rt, actor, args):
    actor.visible = False
    yield from ()


# 熊猫男 · END BOOT FINE
def script_071(rt, actor, args):
    actor.visible = True
    yield from ()


# 猜单词-初始状态 · flag
def script_082(rt, actor, args):
    actor.visible = False
    yield from ()


# 角色3 · Num 2
def script_084(rt, actor, args):
    rt.backdrop('bedroom2')
    yield from ()


# 角色3 · flag
def script_085(rt, actor, args):
    rt.backdrop('bedroom1')
    yield from ()


# 角色1 · Num 2
def script_086(rt, actor, args):
    actor.visible = False
    yield from ()


# 角色1 · flag
def script_087(rt, actor, args):
    actor.visible = True
    yield from ()


# Devin · Num 2
def script_088(rt, actor, args):
    actor.visible = False
    yield from ()


# Devin · flag
def script_089(rt, actor, args):
    rt.monitor(actor, '算对个数', False)
    rt.monitor(actor, '备忘列表', False, is_list=True)
    rt.monitor(actor, '单词库', False, is_list=True)
    rt.play(actor, 'back.mp3')
    actor.visible = True
    yield from rt.wait(1)
    yield from rt.say_for(actor, 'Hmm...到底是"applo"还是"apple"?', 2.6, thinking=True)
    rt.broadcast('Hmm...到底是"applo"还是"apple"?')
    yield from ()


# Avery · flag
def script_090(rt, actor, args):
    actor.visible = False
    yield from ()


# Avery · 说 %s
def script_091(rt, actor, args):
    rt.write(actor, '1', '1')
    rt.write(actor, '2', 0)
    rt.write(actor, '3', '')
    for _ in range(rt.repeat_count(len(rt.text(args['1'])))):
        rt.write(actor, '2', rt.letter(rt.read(actor, '1'), args['1']))
        rt.write(actor, '3', (rt.text(rt.read(actor, '3')) + rt.text(rt.read(actor, '2'))))
        rt.say(actor, rt.read(actor, '3'))
        rt.change(actor, '1', 1)
        yield from rt.wait(0.13)
        yield
    yield from rt.wait(0.7)
    rt.say(actor, '')
    yield from ()


# Avery · bedroom2
def script_092(rt, actor, args):
    actor.visible = True
    yield from rt.wait(0.5)
    yield from rt.call(actor, '说 %s', '从前有座山，山上有座庙...')
    yield from rt.wait(1)
    rt.broadcast('故事重复')
    yield from ()


# Avery · END BOOT FINE
def script_093(rt, actor, args):
    actor.visible = False
    yield from ()


# Abby · 说 %s
def script_094(rt, actor, args):
    rt.write(actor, '1', '1')
    rt.write(actor, '2', 0)
    rt.write(actor, '3', '')
    for _ in range(rt.repeat_count(len(rt.text(args['1'])))):
        rt.write(actor, '2', rt.letter(rt.read(actor, '1'), args['1']))
        rt.write(actor, '3', (rt.text(rt.read(actor, '3')) + rt.text(rt.read(actor, '2'))))
        rt.say(actor, rt.read(actor, '3'))
        rt.change(actor, '1', 1)
        yield from rt.wait(0.05)
        yield
    yield from rt.wait(1)
    rt.say(actor, '')
    yield from ()


# Abby · 故事重复
def script_095(rt, actor, args):
    yield from rt.call(actor, '说 %s', '这个故事都已经讲了这么多遍了，我都不想听了')
    yield from rt.wait(1)
    rt.broadcast('END 重复 NULL')
    yield from ()


# Abby · flag
def script_096(rt, actor, args):
    actor.visible = False
    yield from ()


# Abby · END BOOT FINE
def script_097(rt, actor, args):
    actor.visible = False
    yield from ()


# Abby · bedroom2
def script_098(rt, actor, args):
    actor.visible = True
    yield from ()


# 熊猫男3 · Num 2
def script_099(rt, actor, args):
    actor.visible = False
    yield from ()


# 熊猫男3 · flag
def script_100(rt, actor, args):
    rt.move(actor, 174, 194)
    actor.visible = False
    yield from ()


# 熊猫男3 · Hmm...到底是"applo"还是"apple"?
def script_101(rt, actor, args):
    yield from rt.wait(0.3)
    actor.visible = True
    yield from rt.glide(actor, 0.5, 174, 71)
    yield from rt.say_for(actor, '如果有单词不会写，就用"单词纠错"吧 ！', 2)
    rt.broadcast('Num 2')
    yield from ()


# 熊猫男2 · bedroom2
def script_102(rt, actor, args):
    actor.visible = True
    yield from ()


# 熊猫男2 · END BOOT FINE
def script_103(rt, actor, args):
    actor.visible = False
    yield from ()


# 熊猫男2 · END 重复 NULL
def script_104(rt, actor, args):
    actor.visible = True
    yield from rt.glide(actor, 0.5, 154, 52)
    yield from rt.say_for(actor, '如果想听许多不同的，好听的故事的话，就来"故事制造机"', 3)
    rt.broadcast('END BOOT FINE')
    yield from ()


# 熊猫男2 · flag
def script_105(rt, actor, args):
    rt.move(actor, 154, 198)
    actor.visible = False
    yield from ()


# 熊猫男2 · bedroom2
def script_106(rt, actor, args):
    actor.visible = False
    yield from ()


# 单词纠正器 · flag
def script_110(rt, actor, args):
    actor.visible = False
    yield from ()


# 单词纠正器 · END BOOT FINE
def script_111(rt, actor, args):
    actor.visible = True
    yield from ()


# 单词纠正器 · flag
def script_112(rt, actor, args):
    actor.visible = False
    yield from ()


# 故事制造机 · END BOOT FINE
def script_116(rt, actor, args):
    actor.visible = True
    yield from ()


# 故事制造机 · flag
def script_117(rt, actor, args):
    actor.visible = False
    yield from ()


# 炼丹炉 · flag
def script_124(rt, actor, args):
    actor.visible = False
    yield from ()


# 炼丹炉 · flag
def script_125(rt, actor, args):
    actor.visible = False
    yield from ()


SCRIPTS = (
    ('Stage', 'receive', 'END BOOT FINE', script_000),
    ('Stage', 'receive', 'Num 2', script_001),
    ('Stage', 'flag', None, script_002),
    ('数字左侧', 'flag', None, script_006),
    ('加', 'flag', None, script_010),
    ('数字右侧', 'flag', None, script_014),
    ('Clock Face', 'flag', None, script_017),
    ('Clock Face', 'flag', None, script_018),
    ('等于', 'flag', None, script_021),
    ('答对啦', 'flag', None, script_028),
    ('Minutes', 'flag', None, script_030),
    ('Minutes', 'flag', None, script_033),
    ('Hours', 'flag', None, script_035),
    ('Hours', 'flag', None, script_038),
    ('按钮-添加备忘', 'flag', None, script_042),
    ('按钮-增加困难', 'flag', None, script_046),
    ('按钮-增加地点', 'flag', None, script_050),
    ('按钮-再讲一个', 'flag', None, script_054),
    ('再也忘不了', 'flag', None, script_058),
    ('再也忘不了', 'receive', 'END BOOT FINE', script_059),
    ('再也忘不了', 'flag', None, script_060),
    ('试试谁最强', 'receive', 'END BOOT FINE', script_064),
    ('试试谁最强', 'flag', None, script_065),
    ('熊猫男', 'receive', 'END BOOT FINE', script_071),
    ('猜单词-初始状态', 'flag', None, script_082),
    ('角色3', 'receive', 'Num 2', script_084),
    ('角色3', 'flag', None, script_085),
    ('角色1', 'receive', 'Num 2', script_086),
    ('角色1', 'flag', None, script_087),
    ('Devin', 'receive', 'Num 2', script_088),
    ('Devin', 'flag', None, script_089),
    ('Avery', 'flag', None, script_090),
    ('Avery', 'backdrop', 'bedroom2', script_092),
    ('Avery', 'receive', 'END BOOT FINE', script_093),
    ('Abby', 'receive', '故事重复', script_095),
    ('Abby', 'flag', None, script_096),
    ('Abby', 'receive', 'END BOOT FINE', script_097),
    ('Abby', 'backdrop', 'bedroom2', script_098),
    ('熊猫男3', 'receive', 'Num 2', script_099),
    ('熊猫男3', 'flag', None, script_100),
    ('熊猫男3', 'receive', 'Hmm...到底是"applo"还是"apple"?', script_101),
    ('熊猫男2', 'backdrop', 'bedroom2', script_102),
    ('熊猫男2', 'receive', 'END BOOT FINE', script_103),
    ('熊猫男2', 'receive', 'END 重复 NULL', script_104),
    ('熊猫男2', 'flag', None, script_105),
    ('熊猫男2', 'backdrop', 'bedroom2', script_106),
    ('单词纠正器', 'flag', None, script_110),
    ('单词纠正器', 'receive', 'END BOOT FINE', script_111),
    ('单词纠正器', 'flag', None, script_112),
    ('故事制造机', 'receive', 'END BOOT FINE', script_116),
    ('故事制造机', 'flag', None, script_117),
    ('炼丹炉', 'flag', None, script_124),
    ('炼丹炉', 'flag', None, script_125),
)


PROCEDURES = {
    ('Avery', '说 %s'): (['1'], [''], script_091),
    ('Abby', '说 %s'): (['1'], [''], script_094),
}
