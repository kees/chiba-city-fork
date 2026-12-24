#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Capture screenshots of key game states with a virtual display, for
# checking changes without a monitor. Output: build/shots/*.png and logs.
set -u
cd "$(dirname "$0")/.."
out=build/shots
mkdir -p "$out"
GODOT=${GODOT:-godot}
fail=0

# ONLY=regex limits the run to matching shot names, e.g. ONLY='^0[5-7]'.
shot() {
	local name=$1
	shift
	[[ $name =~ ${ONLY:-.} ]] || return 0
	xvfb-run -a -s "-screen 0 1920x1080x24" \
		"$GODOT" --path game --resolution 1920x1080 --audio-driver Dummy \
		-- --shot="$PWD/$out/$name.png" "$@" > "$out/$name.log" 2>&1
	if grep -E "SCRIPT ERROR|SHADER ERROR|Parse Error|ERROR:" "$out/$name.log" \
			| grep -vE "resources still in use at exit" > "$out/$name.err"; then
		echo "$name: errors (see $out/$name.err)"
		fail=1
	fi
	[ -f "$out/$name.png" ] && echo "$name: ok" || { echo "$name: no screenshot"; fail=1; }
}

V=visited_hotel_corridor
# Kuroda waits in the hallway once the hatch has refused the player.
K=$V,kuroda_here
shot 01_title --wait=1.5
shot 02_street_intro --scene=street --wait=3.5 --delay=0.5
shot 03_street_hover --scene=street --flags=$K --action=hover:kuroda --wait=2
shot 04_street_choice --scene=street --flags=$V --action="talk:door" --wait=2 --delay=0.2
shot 04b_street_kuroda --scene=street --flags=$K --portrait=3 --action="talk:kuroda" \
	--wait=2 --delay=2.5
shot 05_cyber_start --scene=cyberspace --target=housing_registry --wait=4
# Round one after PROBE: the shell whole around the core, the intents
# read, and the buttons' exposed damage (the site's cyberspace picture).
shot 06_cyber_fight --scene=cyberspace --target=housing_registry \
	--action="play:PROBE" --wait=1 --delay=4
shot 07_cyber_win --scene=cyberspace --target=housing_registry \
	--action="play:PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE,END,SPIKE,SPIKE" \
	--wait=1 --delay=30
shot 07b_bank_fight --scene=cyberspace --target=bank_ledger \
	--action="play:PROBE,SPIKE,SPIKE,END,DRILL,SPIKE" --wait=1 --delay=8
shot 07c_bank_win --scene=cyberspace --target=bank_ledger \
	--action="play:PROBE,SPIKE,SPIKE,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,GHOST,END,SPIKE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE" \
	--wait=1 --delay=30
shot 08_street_after --scene=street --flags=$K,lease_recovered,met_kuroda \
	--action=hover:door --wait=2
shot 09_street_kuroda_left --scene=street --flags=$V,lease_recovered,met_kuroda,kuroda_left \
	--wait=2
shot 10_pause --scene=street --flags=$V --action=pause --wait=2
shot 13_faraday_intro --scene=street --location=faraday --wait=3.5 --delay=0.5
shot 14_faraday_juno --scene=street --location=faraday --flags=visited_faraday \
	--action=talk:juno --wait=2 --delay=2.5
shot 15_faraday_hover --scene=street --location=faraday --flags=visited_faraday,met_juno \
	--action=hover:juno --wait=2
shot 16_travel --scene=street --flags=$V --action=goto:faraday --wait=1.5 --delay=3.5
shot 16_loading --scene=street --action=loading --wait=1.5
U=$V,item_kuroda_card,note_capsule_0917,note_emergency_exit,met_kuroda
shot 16_hud_unread --scene=street --flags=$U --wait=2
shot 16_browse_items --scene=street --flags=$U --action=browse:1 --wait=2
shot 16_browse_knowledge --scene=street --flags=$U --action=browse:2 --wait=2
shot 11_settings --action=settings --wait=1.5
shot 11b_licenses --action=licenses --wait=1.5
shot 11c_licenses_engine --action=licenses:ENGINE_PARTS --wait=1.5
shot 20_save_slots --scene=street --location=faraday --flags=visited_faraday --money=3000 \
	--action="saveslot:2;saves:save" --wait=2
shot 21_title_load --action=load --wait=1.5
shot 22_pachinko_intro --scene=street --location=pachinko --wait=3.5 --delay=0.5
shot 23_tokiwa --scene=street --location=pachinko --flags=visited_pachinko \
	--action=talk:tokiwa --wait=2 --delay=2.5
shot 24_shop --scene=street --location=pachinko --flags=visited_pachinko,met_tokiwa \
	--money=2100 --action=shop:tokiwa --wait=2
shot 24b_shop_raiju --scene=street --location=pachinko \
	--flags=visited_pachinko,met_tokiwa,director_called --money=5000 --action=shop:tokiwa --wait=2
shot 25_tokiwa_cut --scene=street --location=pachinko \
	--flags=visited_pachinko,met_tokiwa,tokiwa_deal,bank_recovered --money=3000 \
	--action=talk:tokiwa --wait=2 --delay=2.5
shot 26_pachinko_hover --scene=street --location=pachinko --flags=visited_pachinko,met_tokiwa \
	--action=hover:booth --wait=2
shot 27_noodle_intro --scene=street --location=noodle --wait=3.5 --delay=0.5
shot 28_gonda --scene=street --location=noodle --flags=visited_noodle,met_gonda,asked_face \
	--action=talk:gonda --wait=2 --delay=1.5
shot 29_noodle_hover --scene=street --location=noodle --flags=visited_noodle,met_gonda \
	--action=hover:rating --wait=2
shot 30_map --scene=street --location=pachinko --flags=visited_pachinko,met_gonda,knows_auction \
	--action=map --wait=2
shot 31_sunny_fight --scene=cyberspace --target=sunny_support \
	--action="play:PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END" --wait=1 --delay=8
A=knows_auction,knows_second_wind,lease_recovered,visited_auction,met_ebara
shot 32_auction_intro --scene=street --location=auction --flags=knows_auction --wait=3.5 --delay=0.5
shot 33_ebara_refused --scene=street --location=auction --flags=$A \
	--action=talk:ebara --wait=2 --delay=1.5
shot 34_items --scene=street --location=auction --flags=$A,item_kuroda_card,item_bidder_paddle \
	--money=1200 --action=items --wait=2
shot 35_ledger_fight --scene=cyberspace --target=mizuchi_ledger \
	--action="play:PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END" --wait=1 --delay=8
shot 36_harbor --scene=street --location=harbor --flags=knows_harbor,met_fuse \
	--action=talk:fuse --wait=3 --delay=1.5
shot 37_karaoke --scene=street --location=karaoke --flags=knows_encore,met_sakurai,sang_tried \
	--action=talk:sakurai --wait=3 --delay=1.5
shot 38_depot --scene=street --location=depot --flags=knows_depot,met_depot \
	--action=talk:kuroda --wait=3 --delay=1.5
shot 39_datacenter --scene=street --location=datacenter --flags=knows_datacenter \
	--wait=3.5 --delay=0.5
shot 40_copy_duel --scene=cyberspace --target=copy_duel --programs=SPIKE:2 \
	--action="play:PROBE,SPIKE,SPIKE,END,SPIKE,DRILL,END,SPIKE,MIRROR,END" --wait=1 --delay=8
shot 41_escalation --scene=cyberspace --target=sunny_escalation \
	--action="play:PROBE,DRILL,END,SPIKE,SPIKE,MIRROR,END" --wait=1 --delay=8
shot 42_callcenter --scene=street --location=callcenter --flags=knows_callcenter,met_aoki \
	--action=talk:aoki --wait=3 --delay=1.5
shot 43_retention --scene=cyberspace --target=sunny_retention \
	--action="play:PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END" --wait=1 --delay=8
shot 44_clinic --scene=street --location=clinic --flags=knows_clinic,met_imai \
	--action=talk:imai --wait=3 --delay=1.5
shot 45_implants --scene=street --location=clinic \
	--flags=knows_clinic,met_imai,medical_recovered,license_recovered --money=8000 \
	--action=shop:imai --wait=2
shot 46_kcf --scene=street --location=kcf --flags=copy_decided,knows_kcf --wait=3.5 --delay=0.5
shot 47_sunny_core --scene=cyberspace --target=sunny_core \
	--action="play:PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END" --wait=1 --delay=8
shot 48_epilogue --scene=ending --flags=copy_partner,sunny_retrained,kuroda_convinced,juno_paid2 \
	--wait=1 --delay=2
shot 49_epilogue_sunny --scene=ending --flags=copy_name,sunny_rated,claim_stalled \
	--action=card:2 --wait=1 --delay=2
shot 49b_credits --scene=ending --action=credits --wait=1 --delay=2
P=HAMMER:1,DECOY:1,WORM:1,DRILL:2
shot 17_deck --scene=street --flags=$V --programs=$P --action=deck --wait=2
shot 17b_deck_raiju --scene=street --flags=$V --programs=$P --action="install:raiju;deck" \
	--wait=2
shot 18_jack_choose --scene=street --flags=$V --programs=$P --action=jack:bank_ledger \
	--wait=2
shot 19_cyber_loadout --scene=cyberspace --target=bank_ledger --programs=$P \
	--loadout=PROBE,DRILL,SPIKE,HAMMER,DECOY,WORM --action="play:PROBE,WORM,DECOY" \
	--wait=1 --delay=5
exit $fail
