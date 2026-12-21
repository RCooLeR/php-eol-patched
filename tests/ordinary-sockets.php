<?php
/* CVE-2025-1220 and GH-22617. All listeners are local to this process. */
function socketCheck($condition, $message)
{
    if (!$condition) {
        throw new RuntimeException($message);
    }
}

function persistentClient($api, $address, $port, &$error)
{
    if ($api === 'pfsockopen') {
        return @pfsockopen($address, $port, $errno, $error, 2);
    }
    return @stream_socket_client($address, $errno, $error, 2,
        STREAM_CLIENT_CONNECT | STREAM_CLIENT_PERSISTENT);
}

$host = '127.0.0.1';
$server = stream_socket_server('tcp://' . $host . ':0');
socketCheck(is_resource($server), 'Listen on loopback');
$address = stream_socket_get_name($server, false);
$port = (int) substr(strrchr($address, ':'), 1);
$expected = 'The hostname must not contain null bytes';

$plain = fsockopen($host, $port, $errno, $error, 2);
socketCheck(is_resource($plain), 'Connect without persistence');
fclose(stream_socket_accept($server, 2));
fclose($plain);
$bad = @fsockopen($host . "\0suffix", $port, $errno, $error, 2);
socketCheck($bad === false && $error === $expected, 'Reject a malformed host before adding the port');
$bad = @stream_socket_client('tcp://' . $address . "\0suffix", $errno, $error, 2);
socketCheck($bad === false && $error === $expected, 'Reject a malformed stream address');

foreach (array('pfsockopen', 'stream_socket_client') as $api) {
    $target = $api === 'pfsockopen' ? $host : 'tcp://' . $address;
    $first = persistentClient($api, $target, $port, $error);
    socketCheck(is_resource($first), "$api connects");
    $peer = stream_socket_accept($server, 2);
    socketCheck(is_resource($peer), "$api reaches the listener");

    // Match the complete cached host and port before the embedded NUL.
    $invalid = ($api === 'pfsockopen' ? $address : $target) . "\0suffix";
    $bad = persistentClient($api, $invalid, $port, $error);
    socketCheck($bad === false && $error === $expected, "$api rejects a malformed address after caching");
    $again = persistentClient($api, $target, $port, $error);
    stream_set_timeout($peer, 2);
    socketCheck(is_resource($again) && fwrite($again, 'x') === 1 && fread($peer, 1) === 'x',
        "$api still reuses the original connection");
    fclose($peer);
    fclose($again);

    // Linux abstract Unix addresses may contain NUL and literal backslashes.
    $prefix = "unix://\0php-" . getmypid() . '-' . $api;
    $clients = array();
    foreach (array("\0b", "\\0b") as $suffix) {
        $name = $prefix . $suffix;
        $listener = stream_socket_server($name);
        socketCheck(is_resource($listener), 'Bind an abstract socket');
        $client = persistentClient($api, $name, 0, $error);
        socketCheck(is_resource($client), "$api connects to an abstract socket");
        $accepted = stream_socket_accept($listener, 2);
        socketCheck(is_resource($accepted), "$api keeps distinct abstract addresses separate");
        $clients[] = array($listener, $client, $accepted);
    }
    foreach ($clients as $sockets) {
        foreach ($sockets as $socket) {
            fclose($socket);
        }
    }
}
fclose($server);
echo "PASS socket hostname checks and persistent connection reuse\n";
