# SIP-58 Sui transfer where mysten/sui's `coinWithBalance` lowering produces:
#   Inputs: [0] FundsWithdrawal(SUI, amount, sender), [1] Pure(recipient)
#   Cmds:   [0] MoveCall 0x2::coin::redeem_funds<SUI>(Input(0))  -> Coin<SUI>
#           [1] TransferObjects([Result(0)], Input(1))
# This is the shape Ledger Live builds for accounts with funds in the address
# balance. Earlier the device blind-signed it because the parser only handled
# `0x2::balance::redeem_funds` (consumed by `balance::send_funds`) but not
# `0x2::coin::redeem_funds` (consumed by `TransferObjects`).

import base64

from application_client.client import Client
from ragger.navigator import NavInsID
from utils import check_signature_validity, run_apdu_and_nav_tasks_concurrently


def test_sign_tx_sui_coin_redeem_funds(backend, scenario_navigator, firmware, navigator):
    client = Client(backend, use_block_protocol=True)
    path = "m/44'/784'/0'/0'/0'"

    _, public_key, _, _ = client.get_public_key(path=path)
    assert len(public_key) == 32

    # Built with @mysten/sui Transaction:
    #   tx.setSender("0x5d91...fdd8")
    #   tx.setGasPayment([])
    #   tx.transferObjects([coinWithBalance({ balance: 3_000_000n })], "0x48e7...c732")
    # Sender: 0x5d917b386f98e4f573439cabc73135208bdc9a87523d2593ac62da9a8f6bfdd8
    # Recipient: 0x48e76327eeb7232abc5e9cb870334a2abe8a2e00140eba2b59b2b4af735ec732
    # Amount: 0.003 SUI (3_000_000 MIST) sourced from address balance
    # Includes the 3-byte Intent prefix (0x00 0x00 0x00) the device parser expects.
    transaction = base64.b64decode(
        "AAAAAAACACBI52Mn7rcjKrxenLhwM0oqvoouABQOuitZsrSvc17HMgIAwMYtAAAA"
        "AAAABwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACA3N1aQNTVUkAAAIA"
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAIEY29pbgxyZWRlZW1fZnVu"
        "ZHMBBwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACA3N1aQNTVUkAAQEB"
        "AAEBAwAAAAABAABdkXs4b5jk9XNDnKvHMTUgi9yah1I9JZOsYtqaj2v92ABdkXs4"
        "b5jk9XNDnKvHMTUgi9yah1I9JZOsYtqaj2v92OgDAAAAAAAAQKs8AAAAAAACAToE"
        "AAAAAAAAATsEAAAAAAAAAAAgTHitrPKi9a2A8n7X1UqmnTp48cpn/e+ez1dU9bi7"
        "d7B+TIRV"
    )
    object_list = []  # SIP-58: gas paid from address balance, no input objects

    def apdu_task():
        return client.sign_tx(path=path, transaction=transaction, object_list=object_list)

    def nav_task():
        if firmware.device.startswith("nano"):
            navigator.navigate_and_compare(
                instructions=[
                    NavInsID.RIGHT_CLICK,  # Transfer SUI
                    NavInsID.RIGHT_CLICK,
                    NavInsID.RIGHT_CLICK,  # From ...
                    NavInsID.RIGHT_CLICK,
                    NavInsID.RIGHT_CLICK,  # To ...
                    NavInsID.RIGHT_CLICK,  # Amount
                    NavInsID.RIGHT_CLICK,  # Max Gas
                    NavInsID.BOTH_CLICK,
                ],
                timeout=10,
                test_case_name=scenario_navigator.test_name,
                path=scenario_navigator.screenshot_path,
                screen_change_before_first_instruction=True,
                screen_change_after_last_instruction=False,
            )
        else:
            scenario_navigator.review_approve()

    def check_result(result):
        assert len(result) == 64
        assert check_signature_validity(public_key, result, transaction)

    run_apdu_and_nav_tasks_concurrently(apdu_task, nav_task, check_result)
