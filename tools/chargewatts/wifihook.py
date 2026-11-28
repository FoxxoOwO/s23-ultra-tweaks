"""Insert the Wi-Fi 7 icon hook into WifiRepositoryImpl.toWifiNetworkModel() (smali, in place).

Samsung's SystemUI already maps WifiNetworkModel$WifiNetworkType.SEVENG to the Wi-Fi 7 status icon,
but toWifiNetworkModel() only ever produces 6E/6/5/NONE, so SEVENG is unreachable and an 802.11be
link shows the Wi-Fi 6 icon. Right before the branch that picks the 6E type, this reads the connected
network's Wi-Fi standard (the same mWifiInfo.getWifiStandard() / mSemFlags.wifiStandard the method
already uses) and, when S23Wifi7.isSeven() says it is Wi-Fi 7 (and the tweak is on), forces the type to
SEVENG and jumps to the join the other branches use. One scratch register is added via .locals.

usage: wifihook.py WifiRepositoryImpl.smali"""
import re, sys

WIFIENTRY = 'Lcom/android/wifitrackerlib/WifiEntry;'
SEMFLAGS = 'Lcom/samsung/android/wifitrackerlib/SemWifiEntryFlags;'
HELPER = 'Lcom/android/systemui/statusbar/S23Wifi7;'

p = sys.argv[1]; L = open(p).read().split('\n')
start = next(i for i, l in enumerate(L) if l.startswith('.method') and ' toWifiNetworkModel(' in l)
end = next(i for i in range(start, len(L)) if L[i].startswith('.end method'))
assert not any('S23Wifi7' in l for l in L[start:end]), 'already hooked'

# non-static, one WifiEntry param -> p1 is the WifiEntry
assert ' static ' not in L[start] and ('(%s)' % WIFIENTRY) in L[start], 'unexpected method shape'

# the SIXGE assignment anchors the 6E branch; its enum type is the WifiNetworkType descriptor
si, TYPE = None, None
for i in range(start, end):
    m = re.match(r'\s*sget-object \w+, (L[\w/$]+;)->SIXGE:L[\w/$]+;\s*$', L[i])
    if m:
        si = i; TYPE = m.group(1); break   # e.g. Lcom/.../WifiNetworkModel$WifiNetworkType;
assert si is not None, 'SIXGE assignment not found'

# the controlling branch is the nearest if-eqz above SIXGE; insert right before it
ins = next(i for i in range(si, start, -1) if re.match(r'\s*if-eqz \w+, :\w+', L[i]))
# the join the type branches converge on: the first label after SIXGE (move-object ... goto :goto_8)
join = next(L[i].strip()[1:] for i in range(si + 1, end) if re.match(r'\s*:\w+\s*$', L[i]))

# the method's own field accesses (reused verbatim, only the register changes)
assert any(('%s->mWifiInfo:Landroid/net/wifi/WifiInfo;' % WIFIENTRY) in l for l in L[start:end]), 'no mWifiInfo'
assert any(('%s->wifiStandard:I' % SEMFLAGS) in l for l in L[start:end]), 'no SemFlags.wifiStandard'

# add one scratch register
mi = next(i for i in range(start, end) if re.match(r'\s*\.locals \d+', L[i]))
n = int(L[mi].split()[1]); L[mi] = re.sub(r'\.locals \d+', '.locals %d' % (n + 1), L[mi]); t = 'v%d' % n

block = [
    '    iget-object %s, p1, %s->mWifiInfo:Landroid/net/wifi/WifiInfo;' % (t, WIFIENTRY),
    '    if-eqz %s, :s23_w7flags' % t,
    '    invoke-virtual {%s}, Landroid/net/wifi/WifiInfo;->getWifiStandard()I' % t,
    '    move-result %s' % t,
    '    goto :s23_w7have',
    '    :s23_w7flags',
    '    iget-object %s, p1, %s->mSemFlags:%s' % (t, WIFIENTRY, SEMFLAGS),
    '    iget %s, %s, %s->wifiStandard:I' % (t, t, SEMFLAGS),
    '    :s23_w7have',
    '    invoke-static {%s}, %s->isSeven(I)Z' % (t, HELPER),
    '    move-result %s' % t,
    '    if-eqz %s, :s23_w7no' % t,
    '    sget-object p1, %s->SEVENG:%s' % (TYPE, TYPE),
    '    goto :%s' % join,
    '    :s23_w7no',
    '',
]
L[ins:ins] = block
open(p, 'w').write('\n'.join(L))
print('hooked toWifiNetworkModel at line %d, scratch %s, join :%s' % (ins + 1, t, join))
