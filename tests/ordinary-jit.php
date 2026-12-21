<?php
if (empty(opcache_get_status(false)['jit']['on'])) {
    throw new RuntimeException('OPcache JIT did not start');
}

function ordinaryJitSum($count)
{
    $sum = 0;
    for ($i = 0; $i < $count; $i++) {
        $sum += $i;
    }
    return $sum;
}

for ($run = 0; $run < 128; $run++) {
    if (ordinaryJitSum(1000) !== 499500) {
        throw new RuntimeException('Unexpected JIT result');
    }
}
echo 'PASS OPcache JIT ', ini_get('opcache.jit'), "\n";
