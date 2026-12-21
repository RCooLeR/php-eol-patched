<?php
/* Load one script through its search path and real path, then invalidate it. */
$directory = sys_get_temp_dir() . '/php-cache-' . getmypid() . '-' . uniqid();
if (!mkdir($directory, 0700)) {
    throw new RuntimeException('Create cache test directory');
}
$script = $directory . '/ordinary-book.php';
$previous = get_include_path();
try {
    file_put_contents($script, '<?php return "first";');
    set_include_path($directory);
    $first = include 'ordinary-book.php';
    $second = include $script;
    if ($first !== 'first' || $second !== $first || !opcache_is_script_cached($script)) {
        throw new RuntimeException('Resolve both OPcache paths');
    }
    if (!opcache_invalidate($script, true)) {
        throw new RuntimeException('Invalidate cached script');
    }
    file_put_contents($script, '<?php return "second";');
    $updated = include 'ordinary-book.php';
    if ($updated !== 'second') {
        throw new RuntimeException('Refresh indirect cache entry');
    }
} finally {
    set_include_path($previous);
    if (file_exists($script)) {
        unlink($script);
    }
    rmdir($directory);
}
echo "PASS OPcache script lookup and invalidation\n";
