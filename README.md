# check_hetzner_storage_box Icinga/Nagios check command

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests](https://github.com/viafintech/check_hetzner_storage_box/actions/workflows/tests.yml/badge.svg)](https://github.com/viafintech/check_hetzner_storage_box/actions/workflows/tests.yml)

This check can be used with Icinga and Nagios and will check the free space of your Hetzner Storage Box and alerts you if it is below certain thresholds. Snapshots count as used space because they take up the capacity of your Storage Box.

## Requirements

`check_hetzner_storage_box` requires Python 3.10 or newer and is tested with Python 3.10 to 3.15.

This check command depends on the following python modules:
 * requests

**Installation on Debian / Ubuntu**
```
apt install python3-requests
```

**Installation using the requirements file with pip**
```
pip install -r requirements.txt
```

## Usage

```
usage: check_hetzner_storage_boxes.py [-h] -s STORAGE_BOX -t TOKEN
                                      [-w WARNING] [-c CRITICAL]

Nagios/Icinga check for Hetzner Storage Boxes using Console API.

optional arguments:
  -h, --help            show this help message and exit
  -s STORAGE_BOX, --storage-box STORAGE_BOX
                        Enter the Storage Box ID (numeric).
  -t TOKEN, --token TOKEN
                        Hetzner Console API Token.
  -w WARNING, --warning WARNING
                        WARNING threshold in percent (free space). Default
                        10%.
  -c CRITICAL, --critical CRITICAL
                        CRITICAL threshold in percent (free space). Default
                        5%.
```

With a WARNING treshold of 10.0% and CRITICAL treshold of 5.0% (default).
```
./check_hetzner_storage_box.py -s <STORAGE_BOX_ID> -t '<API_TOKEN>'
OK - Free disk size of Storage Box #123456 (Backup-Box-1) is currently 59.6%
```

With own WARNING and CRITICAL tresholds.

```
./check_hetzner_storage_box.py -s <STORAGE_BOX_ID> -t '<API_TOKEN>' -w 25 -c 15
CRITICAL - Free disk size of Storage Box #123457 (Backup-Box-2) is less than 15.0% of the quota!
```

#### Performance Data

The check also prints out performance data that can be used to generate some nice graphs in Icinga2 or any other tool. Here is what it looks like (exmaple):

```
OK -  The ... |Usage=3882418.0MB;4718592.0;4980736.0;0;5242880.0
```

## Running the tests

The tests need neither an API token nor network access.

```
pip install -r requirements.txt
python -m unittest -v
```

## Contribution and License

Feel free to contribute. It's licensed under the [MIT LICENSE](LICENSE).
