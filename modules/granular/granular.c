#include <stdint.h>

typedef struct {
    uint32_t position;
    uint32_t step;
    uint32_t phase;
    uint32_t phase_step;
    uint32_t remaining;
    uint32_t subposition;
} GrGrain;

typedef struct {
    uint32_t active;
    uint32_t slot;
    uint32_t sample_frames;
    uint32_t bytes_per_frame;
    uint32_t scan_position;
    uint32_t scan_step;
    uint32_t grain_frames;
    uint32_t hop_frames;
    uint32_t density;
    uint32_t scatter_frames;
    uint32_t until_spawn;
    uint32_t next_grain;
    uint32_t random;
    GrGrain grains[4];
    uint32_t raw_pool_frames;
    uint32_t pool_flags;
    uint32_t pool_gen;
    uint32_t published_gen;
    uint32_t pool_ready;
    uint32_t bank;
    uint32_t part;
    uint32_t eng_bank_part;
    uint32_t part_mach;
    uint32_t part_signed;
    uint32_t live_mach;
    uint32_t voice_mach;
    uint32_t voice_settings;
    uint32_t voice_gen;
    uint32_t voice_was_alive;
    uint32_t base_slot;
    uint32_t win_start;
    uint32_t win_end;
    uint32_t scan_dir;
    uint32_t pan_sign;
    uint32_t fx_params;
    uint32_t rec_live_pos;
    uint32_t reserved[5];
} GrTrack;

typedef char gr_track_size_check[sizeof(GrTrack) == 256u ? 1 : -1];

#define TRACKS 8u
#define PARTS_PER_BANK 4u
#define FLEX_SLOTS 128u
#define RECORDER_SLOT_BASE 128u
#define TOTAL_SLOTS 136u
#define GRAIN_COUNT 4u
#define GRAIN_HANN_ONE 128u
#define VOICE_BASE 0x800049d8u
#define VOICE_STRIDE 0xa8u
#define VOICE_SETTINGS_OFFSET 8u
#define VOICE_MACH_OFFSET 20u
#define VOICE_SLOT_OFFSET 21u
#define VOICE_GEN_OFFSET 0x90u
#define FP_POINTER 0x800062a8u
#define SETUP_RECORD_OFFSET 0x18u
#define CURSOR_POINTER 0x80001c80u
#define PING_NOW 0x800000e0u
#define LIVE_MACH_BASE 0x80000eb4u
#define ENG_BANK_PART 0x80001828u
#define ENG_TRK_BANK 0x8000182au
#define ENG_TRK_PART 0x80001832u
#define KILL_MASK 0x8000184bu
#define NIBBLE_BASE 0x46104d0cu
#define POOL_READY_FLAG 0x46105408u
#define BANK_BLOB 0x400e21e0u
#define BANK_STRIDE 0x9b340u
#define BANK_POINTER 0x46c82456u
#define PART_INDEX 0x100b14cfu
#define PART_SIZE 6322u
#define PART_OFFSET 0x8ed80u
#define PART_MACHINE_OFFSET 0x22u
#define PART_SIG_OFFSET 0x3cu
#define PART_MACH_OFFSET 0x8eda2u
#define SLOT_OFFSET 0x8f04bu
#define SETTINGS_BASE 0x100b14f0u
#define SETTINGS_STRIDE 0x448u
#define SETTINGS_TRIM_START 300u
#define SETTINGS_TRIM_END 304u
#define SETTINGS_SLICES_OFFSET 312u
#define SETTINGS_SLICE_COUNT 1092u
#define POOL_PUB_GEN 0x46c920a4u
#define POOL_STATE 0x46c922c4u
#define POOL_STATE_STRIDE 44u
#define POOL_PAGE_TABLE_PTR 0x80006914u
#define POOL_ROW_TABLE_PTR 0x80006918u
#define ARENA_PAGE_BYTES 6144u
#define REC_BANK_BITS 0x80004f18u
#define REC_STATE_BASE 0x80004f1cu
#define REC_STATE_STRIDE 84u
#define REC_BANK_STRIDE 672u
#define RENDER_STATE_POINTER 0x800062a4u
#define POSITION_SHIFT 8u
#define POSITION_ONE (1u << POSITION_SHIFT)
#define PHASE_CYCLE (1u << 24)
#define GRAIN_REVERSE_BIT 0x80000000u
#define TRACK_GRAIN_REV_BIT 0x100u
#define TRACK_SCAN_REV_BIT 0x200u
#define TRACK_SLICE_WIN_BIT 0x400u
#define TRACK_LOOP_SHIFT 12u
#define FLEX_PLAYBACK 0x400d31aeu
#define FLEX_PLAYBACK_SIZE 0x192u
#define PAGE_TITLE_OFFSET 0x009u
#define PAGE_NAMES_OFFSET 0x016u
#define PAGE_DEFAULTS_OFFSET 0x05eu
#define PAGE_MIN_OFFSET 0x06au
#define PAGE_COUNT_OFFSET 0x09au
#define PAGE_FORMATTERS_OFFSET 0x0cau
#define PAGE_WIDGETS_OFFSET 0x0fau
#define PAGE_HANDLERS_OFFSET 0x12au
#define TOGGLE_FORMATTER 0x4003c14cu
#define TOGGLE_WIDGET 0x40046f10u
#define STOCK_RENDERER 0x40004008u
#define PITCH_MIN 4u
#define PITCH_MAX 124u

extern const uint8_t ARENA_BASE[];
extern const uint8_t gr_mc_defaults[12];

/* Q16 rates: stock FLEX uses five raw units per semitone, centred on 64. */
static const uint32_t gr_pitch_steps[PITCH_MAX - PITCH_MIN + 1u] = {
    32768u, 33149u, 33534u, 33924u, 34318u, 34716u, 35120u, 35528u,
    35941u, 36358u, 36781u, 37208u, 37641u, 38078u, 38520u, 38968u,
    39421u, 39879u, 40342u, 40811u, 41285u, 41765u, 42250u, 42741u,
    43238u, 43740u, 44248u, 44762u, 45283u, 45809u, 46341u, 46879u,
    47424u, 47975u, 48533u, 49097u, 49667u, 50244u, 50828u, 51419u,
    52016u, 52620u, 53232u, 53850u, 54476u, 55109u, 55749u, 56397u,
    57052u, 57715u, 58386u, 59064u, 59751u, 60445u, 61147u, 61858u,
    62576u, 63304u, 64039u, 64783u, 65536u, 66297u, 67068u, 67847u,
    68635u, 69433u, 70240u, 71056u, 71882u, 72717u, 73562u, 74416u,
    75281u, 76156u, 77041u, 77936u, 78841u, 79758u, 80684u, 81622u,
    82570u, 83530u, 84500u, 85482u, 86475u, 87480u, 88497u, 89525u,
    90565u, 91617u, 92682u, 93759u, 94848u, 95950u, 97065u, 98193u,
    99334u, 100488u, 101656u, 102837u, 104032u, 105241u, 106464u, 107701u,
    108952u, 110218u, 111499u, 112794u, 114105u, 115431u, 116772u, 118129u,
    119501u, 120890u, 122295u, 123715u, 125153u, 126607u, 128078u, 129567u,
    131072u,
};

/* Raised-cosine Hann grain window (0..128): exact partition of unity for 2 and 4 grains. */
static const uint8_t gr_hann_table[1024] = {
    0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,
    0u, 0u, 0u, 0u, 0u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u,
    1u, 1u, 1u, 1u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 3u, 3u,
    3u, 3u, 3u, 3u, 3u, 3u, 3u, 4u, 4u, 4u, 4u, 4u, 4u, 4u, 5u, 5u,
    5u, 5u, 5u, 5u, 5u, 6u, 6u, 6u, 6u, 6u, 6u, 7u, 7u, 7u, 7u, 7u,
    8u, 8u, 8u, 8u, 8u, 9u, 9u, 9u, 9u, 9u, 10u, 10u, 10u, 10u, 10u, 11u,
    11u, 11u, 11u, 11u, 12u, 12u, 12u, 12u, 13u, 13u, 13u, 13u, 14u, 14u, 14u, 14u,
    15u, 15u, 15u, 15u, 16u, 16u, 16u, 16u, 17u, 17u, 17u, 17u, 18u, 18u, 18u, 18u,
    19u, 19u, 19u, 20u, 20u, 20u, 20u, 21u, 21u, 21u, 22u, 22u, 22u, 22u, 23u, 23u,
    23u, 24u, 24u, 24u, 25u, 25u, 25u, 26u, 26u, 26u, 27u, 27u, 27u, 27u, 28u, 28u,
    28u, 29u, 29u, 29u, 30u, 30u, 30u, 31u, 31u, 31u, 32u, 32u, 32u, 33u, 33u, 33u,
    34u, 34u, 35u, 35u, 35u, 36u, 36u, 36u, 37u, 37u, 37u, 38u, 38u, 38u, 39u, 39u,
    40u, 40u, 40u, 41u, 41u, 41u, 42u, 42u, 42u, 43u, 43u, 44u, 44u, 44u, 45u, 45u,
    45u, 46u, 46u, 47u, 47u, 47u, 48u, 48u, 48u, 49u, 49u, 50u, 50u, 50u, 51u, 51u,
    52u, 52u, 52u, 53u, 53u, 53u, 54u, 54u, 55u, 55u, 55u, 56u, 56u, 57u, 57u, 57u,
    58u, 58u, 59u, 59u, 59u, 60u, 60u, 60u, 61u, 61u, 62u, 62u, 62u, 63u, 63u, 64u,
    64u, 64u, 65u, 65u, 66u, 66u, 66u, 67u, 67u, 68u, 68u, 68u, 69u, 69u, 69u, 70u,
    70u, 71u, 71u, 71u, 72u, 72u, 73u, 73u, 73u, 74u, 74u, 75u, 75u, 75u, 76u, 76u,
    76u, 77u, 77u, 78u, 78u, 78u, 79u, 79u, 80u, 80u, 80u, 81u, 81u, 81u, 82u, 82u,
    83u, 83u, 83u, 84u, 84u, 84u, 85u, 85u, 86u, 86u, 86u, 87u, 87u, 87u, 88u, 88u,
    88u, 89u, 89u, 90u, 90u, 90u, 91u, 91u, 91u, 92u, 92u, 92u, 93u, 93u, 93u, 94u,
    94u, 95u, 95u, 95u, 96u, 96u, 96u, 97u, 97u, 97u, 98u, 98u, 98u, 99u, 99u, 99u,
    100u, 100u, 100u, 101u, 101u, 101u, 101u, 102u, 102u, 102u, 103u, 103u, 103u, 104u, 104u, 104u,
    105u, 105u, 105u, 106u, 106u, 106u, 106u, 107u, 107u, 107u, 108u, 108u, 108u, 108u, 109u, 109u,
    109u, 110u, 110u, 110u, 110u, 111u, 111u, 111u, 111u, 112u, 112u, 112u, 112u, 113u, 113u, 113u,
    113u, 114u, 114u, 114u, 114u, 115u, 115u, 115u, 115u, 116u, 116u, 116u, 116u, 117u, 117u, 117u,
    117u, 117u, 118u, 118u, 118u, 118u, 118u, 119u, 119u, 119u, 119u, 119u, 120u, 120u, 120u, 120u,
    120u, 121u, 121u, 121u, 121u, 121u, 122u, 122u, 122u, 122u, 122u, 122u, 123u, 123u, 123u, 123u,
    123u, 123u, 123u, 124u, 124u, 124u, 124u, 124u, 124u, 124u, 125u, 125u, 125u, 125u, 125u, 125u,
    125u, 125u, 125u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 127u, 127u, 127u,
    127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 128u, 128u, 128u, 128u,
    128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u,
    128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u, 128u,
    128u, 128u, 128u, 128u, 128u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u, 127u,
    127u, 127u, 127u, 127u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 126u, 125u, 125u,
    125u, 125u, 125u, 125u, 125u, 125u, 125u, 124u, 124u, 124u, 124u, 124u, 124u, 124u, 123u, 123u,
    123u, 123u, 123u, 123u, 123u, 122u, 122u, 122u, 122u, 122u, 122u, 121u, 121u, 121u, 121u, 121u,
    120u, 120u, 120u, 120u, 120u, 119u, 119u, 119u, 119u, 119u, 118u, 118u, 118u, 118u, 118u, 117u,
    117u, 117u, 117u, 117u, 116u, 116u, 116u, 116u, 115u, 115u, 115u, 115u, 114u, 114u, 114u, 114u,
    113u, 113u, 113u, 113u, 112u, 112u, 112u, 112u, 111u, 111u, 111u, 111u, 110u, 110u, 110u, 110u,
    109u, 109u, 109u, 108u, 108u, 108u, 108u, 107u, 107u, 107u, 106u, 106u, 106u, 106u, 105u, 105u,
    105u, 104u, 104u, 104u, 103u, 103u, 103u, 102u, 102u, 102u, 101u, 101u, 101u, 101u, 100u, 100u,
    100u, 99u, 99u, 99u, 98u, 98u, 98u, 97u, 97u, 97u, 96u, 96u, 96u, 95u, 95u, 95u,
    94u, 94u, 93u, 93u, 93u, 92u, 92u, 92u, 91u, 91u, 91u, 90u, 90u, 90u, 89u, 89u,
    88u, 88u, 88u, 87u, 87u, 87u, 86u, 86u, 86u, 85u, 85u, 84u, 84u, 84u, 83u, 83u,
    83u, 82u, 82u, 81u, 81u, 81u, 80u, 80u, 80u, 79u, 79u, 78u, 78u, 78u, 77u, 77u,
    76u, 76u, 76u, 75u, 75u, 75u, 74u, 74u, 73u, 73u, 73u, 72u, 72u, 71u, 71u, 71u,
    70u, 70u, 69u, 69u, 69u, 68u, 68u, 68u, 67u, 67u, 66u, 66u, 66u, 65u, 65u, 64u,
    64u, 64u, 63u, 63u, 62u, 62u, 62u, 61u, 61u, 60u, 60u, 60u, 59u, 59u, 59u, 58u,
    58u, 57u, 57u, 57u, 56u, 56u, 55u, 55u, 55u, 54u, 54u, 53u, 53u, 53u, 52u, 52u,
    52u, 51u, 51u, 50u, 50u, 50u, 49u, 49u, 48u, 48u, 48u, 47u, 47u, 47u, 46u, 46u,
    45u, 45u, 45u, 44u, 44u, 44u, 43u, 43u, 42u, 42u, 42u, 41u, 41u, 41u, 40u, 40u,
    40u, 39u, 39u, 38u, 38u, 38u, 37u, 37u, 37u, 36u, 36u, 36u, 35u, 35u, 35u, 34u,
    34u, 33u, 33u, 33u, 32u, 32u, 32u, 31u, 31u, 31u, 30u, 30u, 30u, 29u, 29u, 29u,
    28u, 28u, 28u, 27u, 27u, 27u, 27u, 26u, 26u, 26u, 25u, 25u, 25u, 24u, 24u, 24u,
    23u, 23u, 23u, 22u, 22u, 22u, 22u, 21u, 21u, 21u, 20u, 20u, 20u, 20u, 19u, 19u,
    19u, 18u, 18u, 18u, 18u, 17u, 17u, 17u, 17u, 16u, 16u, 16u, 16u, 15u, 15u, 15u,
    15u, 14u, 14u, 14u, 14u, 13u, 13u, 13u, 13u, 12u, 12u, 12u, 12u, 11u, 11u, 11u,
    11u, 11u, 10u, 10u, 10u, 10u, 10u, 9u, 9u, 9u, 9u, 9u, 8u, 8u, 8u, 8u,
    8u, 7u, 7u, 7u, 7u, 7u, 6u, 6u, 6u, 6u, 6u, 6u, 5u, 5u, 5u, 5u,
    5u, 5u, 5u, 4u, 4u, 4u, 4u, 4u, 4u, 4u, 3u, 3u, 3u, 3u, 3u, 3u,
    3u, 3u, 3u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 1u, 1u, 1u,
    1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 0u, 0u, 0u, 0u,
    0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,
};

/* Reciprocal lookup round((65536 * 128) / denom) for denom = 129..512 (zero division in gr_mix). */
static const uint16_t gr_inv_weight[384] = {
    65028u, 64528u, 64035u, 63550u, 63072u, 62602u, 62138u, 61681u, 61231u, 60787u, 60350u, 59919u, 59494u, 59075u, 58662u, 58254u,
    57852u, 57456u, 57065u, 56680u, 56299u, 55924u, 55554u, 55188u, 54828u, 54471u, 54120u, 53773u, 53431u, 53092u, 52759u, 52429u,
    52103u, 51782u, 51464u, 51150u, 50840u, 50534u, 50231u, 49932u, 49637u, 49345u, 49056u, 48771u, 48489u, 48210u, 47935u, 47663u,
    47393u, 47127u, 46864u, 46603u, 46346u, 46091u, 45839u, 45590u, 45344u, 45100u, 44859u, 44620u, 44384u, 44151u, 43919u, 43691u,
    43464u, 43240u, 43019u, 42799u, 42582u, 42367u, 42154u, 41943u, 41734u, 41528u, 41323u, 41121u, 40920u, 40721u, 40525u, 40330u,
    40137u, 39946u, 39756u, 39569u, 39383u, 39199u, 39017u, 38836u, 38657u, 38480u, 38304u, 38130u, 37958u, 37787u, 37617u, 37449u,
    37283u, 37118u, 36954u, 36792u, 36631u, 36472u, 36314u, 36158u, 36003u, 35849u, 35696u, 35545u, 35395u, 35246u, 35099u, 34953u,
    34808u, 34664u, 34521u, 34380u, 34239u, 34100u, 33962u, 33825u, 33689u, 33554u, 33421u, 33288u, 33157u, 33026u, 32897u, 32768u,
    32640u, 32514u, 32388u, 32264u, 32140u, 32018u, 31896u, 31775u, 31655u, 31536u, 31418u, 31301u, 31184u, 31069u, 30954u, 30840u,
    30728u, 30615u, 30504u, 30394u, 30284u, 30175u, 30067u, 29959u, 29853u, 29747u, 29642u, 29537u, 29434u, 29331u, 29229u, 29127u,
    29026u, 28926u, 28827u, 28728u, 28630u, 28533u, 28436u, 28340u, 28244u, 28150u, 28056u, 27962u, 27869u, 27777u, 27685u, 27594u,
    27504u, 27414u, 27324u, 27236u, 27148u, 27060u, 26973u, 26887u, 26801u, 26715u, 26631u, 26546u, 26462u, 26379u, 26297u, 26214u,
    26133u, 26052u, 25971u, 25891u, 25811u, 25732u, 25653u, 25575u, 25497u, 25420u, 25343u, 25267u, 25191u, 25116u, 25041u, 24966u,
    24892u, 24818u, 24745u, 24672u, 24600u, 24528u, 24457u, 24385u, 24315u, 24245u, 24175u, 24105u, 24036u, 23967u, 23899u, 23831u,
    23764u, 23697u, 23630u, 23564u, 23498u, 23432u, 23367u, 23302u, 23237u, 23173u, 23109u, 23046u, 22982u, 22920u, 22857u, 22795u,
    22733u, 22672u, 22611u, 22550u, 22490u, 22429u, 22370u, 22310u, 22251u, 22192u, 22134u, 22075u, 22017u, 21960u, 21902u, 21845u,
    21789u, 21732u, 21676u, 21620u, 21565u, 21509u, 21454u, 21400u, 21345u, 21291u, 21237u, 21183u, 21130u, 21077u, 21024u, 20972u,
    20919u, 20867u, 20815u, 20764u, 20713u, 20662u, 20611u, 20560u, 20510u, 20460u, 20410u, 20361u, 20311u, 20262u, 20214u, 20165u,
    20117u, 20068u, 20021u, 19973u, 19925u, 19878u, 19831u, 19784u, 19738u, 19692u, 19645u, 19600u, 19554u, 19508u, 19463u, 19418u,
    19373u, 19329u, 19284u, 19240u, 19196u, 19152u, 19108u, 19065u, 19022u, 18979u, 18936u, 18893u, 18851u, 18809u, 18766u, 18725u,
    18683u, 18641u, 18600u, 18559u, 18518u, 18477u, 18437u, 18396u, 18356u, 18316u, 18276u, 18236u, 18197u, 18157u, 18118u, 18079u,
    18040u, 18001u, 17963u, 17924u, 17886u, 17848u, 17810u, 17772u, 17735u, 17697u, 17660u, 17623u, 17586u, 17549u, 17513u, 17476u,
    17440u, 17404u, 17368u, 17332u, 17296u, 17261u, 17225u, 17190u, 17155u, 17120u, 17085u, 17050u, 17015u, 16981u, 16947u, 16913u,
    16878u, 16845u, 16811u, 16777u, 16744u, 16710u, 16677u, 16644u, 16611u, 16578u, 16546u, 16513u, 16481u, 16448u, 16416u, 16384u,
};

/* MACHINES client defaults: PLAYBACK (PTCH..SCAT), then SRC SETUP (LOOP=ON, SLCE..SPRD=0). */
const uint8_t gr_mc_defaults[12] = {
    64u, 0u, 48u, 64u, 80u, 0u,
    2u, 0u, 0u, 0u, 0u, 0u
};

GrTrack gr_state[TRACKS] = {0};
uint32_t gr_slot_cache[TOTAL_SLOTS] = {0};
uint8_t gr_page_descriptor[FLEX_PLAYBACK_SIZE] = {0};
uint32_t gr_page_ready = 0;

void gr_pool_read(uint32_t slot, uint32_t frame, uint32_t *data, uint32_t *frames);

static uint32_t gr_slot_for(uint32_t bank, uint32_t part, uint32_t track)
{
    uint32_t offset;

    if (bank == 0u || part >= PARTS_PER_BANK || track >= TRACKS)
        return 0xffu;
    offset = part * PART_SIZE + SLOT_OFFSET + track * 5u;
    return *(volatile uint8_t *)(bank + offset);
}

static uint32_t gr_part_mach_for(uint32_t bank, uint32_t part, uint32_t track)
{
    if (bank == 0u || part >= PARTS_PER_BANK || track >= TRACKS)
        return 0xffu;
    return *(volatile uint8_t *)(bank + part * PART_SIZE + PART_MACH_OFFSET + track);
}

static int gr_is_signed(uint32_t bank, uint32_t part, uint32_t track)
{
    const volatile uint8_t *base;
    const volatile uint8_t *sig;

    if (bank == 0u || part >= PARTS_PER_BANK || track >= TRACKS)
        return 0;
    base = (const volatile uint8_t *)(bank + part * PART_SIZE + PART_OFFSET);
    if (base[PART_MACHINE_OFFSET + track] != 1u)
        return 0;
    sig = base + PART_SIG_OFFSET + track * 30u;
    return sig[0] == 'G' && sig[1] == 'R' && sig[2] == 1u;
}

static int gr_audio_context(uint32_t track, uint32_t *out_bank, uint32_t *out_part)
{
    uint32_t ui_bank_ptr = *(volatile uint32_t *)BANK_POINTER;
    uint32_t eb;
    uint32_t ep;
    uint32_t ab;
    uint32_t ap;
    uint32_t part_idx;

    if (track >= TRACKS)
        return 0;
    eb = *(volatile uint8_t *)(ENG_TRK_BANK + track);
    ep = *(volatile uint8_t *)(ENG_TRK_PART + track);
    ab = *(volatile uint8_t *)ENG_BANK_PART;
    ap = *(volatile uint8_t *)(ENG_BANK_PART + 1u);

    if (ui_bank_ptr >= BANK_BLOB &&
        ui_bank_ptr < BANK_BLOB + 16u * BANK_STRIDE) {
        if (eb < 16u && ep < PARTS_PER_BANK) {
            *out_bank = BANK_BLOB + eb * BANK_STRIDE;
            *out_part = ep;
            return 1;
        }
        if (ab < 16u && ap < PARTS_PER_BANK) {
            *out_bank = BANK_BLOB + ab * BANK_STRIDE;
            *out_part = ap;
            return 1;
        }
        part_idx = *(volatile uint8_t *)PART_INDEX;
        if (part_idx >= PARTS_PER_BANK)
            return 0;
        *out_bank = ui_bank_ptr;
        *out_part = part_idx;
        return 1;
    }

    if (ui_bank_ptr == 0u)
        return 0;
    if (eb < 16u && ep < PARTS_PER_BANK && (eb != 0u || ep != 0u))
        part_idx = ep;
    else if (ab < 16u && ap < PARTS_PER_BANK && (ab != 0u || ap != 0u))
        part_idx = ap;
    else
        part_idx = *(volatile uint8_t *)PART_INDEX;
    if (part_idx >= PARTS_PER_BANK)
        return 0;
    *out_bank = ui_bank_ptr;
    *out_part = part_idx;
    return 1;
}

static int gr_scan_gran_name(uint32_t slot)
{
    const volatile uint8_t *name;
    const volatile uint32_t *words;
    const volatile uint8_t *base;
    uint32_t w;
    uint32_t end;
    uint32_t i;

    if (slot >= TOTAL_SLOTS)
        return 0;
    name = (const volatile uint8_t *)(SETTINGS_BASE + slot * SETTINGS_STRIDE);
    words = (const volatile uint32_t *)name;
    for (w = 0u; w < 64u; ++w) {
        uint32_t v = words[w];
        if ((v - 0x01010101u) & ~v & 0x80808080u)
            break;
    }
    end = w * 4u;
    while (end < 255u && name[end] != 0u)
        ++end;
    i = end;
    while (i > 0u && name[i - 1u] != '/' && name[i - 1u] != '\\')
        --i;
    if (end - i < 4u)
        return 0;
    base = name + i;
    if (((base[0] | 0x20u) != 'g') ||
        ((base[1] | 0x20u) != 'r') ||
        ((base[2] | 0x20u) != 'a') ||
        ((base[3] | 0x20u) != 'n'))
        return 0;
    return 1;
}

static int gr_name_matches(uint32_t slot)
{
    volatile uint32_t *record;
    uint32_t gen;
    uint32_t pub;
    uint32_t key;
    uint32_t cached;
    int match;

    if (slot >= TOTAL_SLOTS)
        return 0;
    record = (volatile uint32_t *)(POOL_STATE + slot * POOL_STATE_STRIDE);
    gen = record[5];
    pub = slot < FLEX_SLOTS
        ? *(volatile uint32_t *)(POOL_PUB_GEN + slot * 4u)
        : gen;
    key = gen & 0x7fffffffu;
    if (key != 0u && gen == pub && record[2] == 0u && record[4] != 0u) {
        cached = gr_slot_cache[slot];
        if ((cached >> 1) == key)
            return (int)(cached & 1u);
        match = gr_scan_gran_name(slot);
        gr_slot_cache[slot] = (key << 1) | (uint32_t)match;
        return match;
    }
    return gr_scan_gran_name(slot);
}

static uint32_t gr_build_page(void)
{
    static const uint8_t names[36] = {
        'P','T','C','H',0,0, 'S','C','A','N',0,0,
        'S','I','Z','E',0,0, 'S','P','E','E','D',0,
        'D','E','N','S',0,0, 'S','C','A','T',0,0
    };
    static const uint8_t setup_names[30] = {
        'S','L','C','E',0,0,
        'S','H','M','R',0,0,
        'R','E','V',0,0,0,
        'S','R','E','V',0,0,
        'S','P','R','D',0,0
    };
    volatile uint8_t *descriptor;
    volatile uint8_t copied_byte;
    volatile uint32_t *words;
    uint32_t i;

    if (!gr_page_ready) {
        descriptor = (volatile uint8_t *)gr_page_descriptor;
        for (i = 0u; i < FLEX_PLAYBACK_SIZE; ++i) {
            copied_byte = ((volatile uint8_t *)FLEX_PLAYBACK)[i];
            descriptor[i] = copied_byte;
        }

        descriptor[PAGE_TITLE_OFFSET + 0u] = 'G';
        descriptor[PAGE_TITLE_OFFSET + 1u] = 'R';
        descriptor[PAGE_TITLE_OFFSET + 2u] = 'A';
        descriptor[PAGE_TITLE_OFFSET + 3u] = 'N';
        descriptor[PAGE_TITLE_OFFSET + 4u] = 'U';
        descriptor[PAGE_TITLE_OFFSET + 5u] = 'L';
        descriptor[PAGE_TITLE_OFFSET + 6u] = 'A';
        descriptor[PAGE_TITLE_OFFSET + 7u] = 'R';
        descriptor[PAGE_TITLE_OFFSET + 8u] = 0u;

        for (i = 0u; i < sizeof(names); ++i) {
            copied_byte = names[i];
            descriptor[PAGE_NAMES_OFFSET + i] = copied_byte;
        }
        for (i = 0u; i < sizeof(setup_names); ++i) {
            copied_byte = setup_names[i];
            descriptor[PAGE_NAMES_OFFSET + 7u * 6u + i] = copied_byte;
        }
        for (i = 0u; i < 12u; ++i) {
            copied_byte = gr_mc_defaults[i];
            descriptor[PAGE_DEFAULTS_OFFSET + i] = copied_byte;
        }
        for (i = 0u; i < 6u; ++i) {
            words = (volatile uint32_t *)(descriptor + PAGE_MIN_OFFSET + i * 4u);
            *words = i == 0u ? PITCH_MIN : 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_COUNT_OFFSET + i * 4u);
            *words = i == 0u ? PITCH_MAX - PITCH_MIN + 1u : 128u;
            words = (volatile uint32_t *)(descriptor + PAGE_FORMATTERS_OFFSET + i * 4u);
            if (i != 0u)
                *words = 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_WIDGETS_OFFSET + i * 4u);
            *words = 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_HANDLERS_OFFSET + i * 4u);
            if (i != 0u)
                *words = 0u;
        }
        for (i = 7u; i < 12u; ++i) {
            int is_toggle = (i == 7u || i == 9u || i == 10u);
            words = (volatile uint32_t *)(descriptor + PAGE_MIN_OFFSET + i * 4u);
            *words = 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_COUNT_OFFSET + i * 4u);
            *words = is_toggle ? 2u : 128u;
            words = (volatile uint32_t *)(descriptor + PAGE_FORMATTERS_OFFSET + i * 4u);
            *words = is_toggle ? TOGGLE_FORMATTER : 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_WIDGETS_OFFSET + i * 4u);
            *words = is_toggle ? TOGGLE_WIDGET : 0u;
        }
        gr_page_ready = 1u;
    }
    return (uint32_t)gr_page_descriptor;
}

uint32_t gr_mc_page(const volatile uint8_t *type_ptr)
{
    (void)type_ptr;
    return gr_build_page();
}

uint32_t gr_resolve_page(uint32_t stock, uint32_t bank, uint32_t part,
                         uint32_t track)
{
    uint32_t slot;

    if (stock != FLEX_PLAYBACK || track >= TRACKS)
        return stock;
    if (gr_is_signed(bank, part, track))
        return gr_build_page();
    slot = gr_slot_for(bank, part, track);
    if (!gr_name_matches(slot))
        return stock;
    return gr_build_page();
}

static uint32_t gr_param(uint32_t parameters, uint32_t index)
{
    return (*(volatile uint16_t *)(parameters + index * 2u) >> 8) & 127u;
}

static uint32_t gr_setup_param(uint32_t parameters, uint32_t index)
{
    return *(volatile uint8_t *)(parameters + SETUP_RECORD_OFFSET + index) & 127u;
}

static uint32_t gr_pitch_step_word(uint32_t raw16)
{
    uint32_t idx;
    uint32_t frac;
    uint32_t s0;
    uint32_t s1;

    if (raw16 <= (PITCH_MIN << 8))
        return gr_pitch_steps[0];
    if (raw16 >= (PITCH_MAX << 8))
        return gr_pitch_steps[PITCH_MAX - PITCH_MIN];
    idx = (raw16 >> 8) - PITCH_MIN;
    frac = raw16 & 255u;
    s0 = gr_pitch_steps[idx];
    if (frac == 0u)
        return s0;
    s1 = gr_pitch_steps[idx + 1u];
    return s0 + (((s1 - s0) * frac + 128u) >> 8);
}

static uint32_t gr_pitch_for(uint32_t parameters)
{
    return gr_pitch_step_word(*(volatile uint16_t *)parameters);
}

static uint32_t gr_grain_span(uint32_t grain_frames, uint32_t pitch)
{
    uint32_t span = (grain_frames * pitch + 65535u) >> 16;
    return span > grain_frames ? span : grain_frames;
}

static void gr_reset(GrTrack *state)
{
    uint32_t i;

    state->active = 0u;
    for (i = 0u; i < GRAIN_COUNT; ++i)
        state->grains[i].remaining = 0u;
}

static uint32_t gr_trig_slot(uint32_t track)
{
    uint32_t voice = VOICE_BASE + track * VOICE_STRIDE;
    uint32_t settings;
    uint32_t offset;
    uint32_t vslot;
    uint32_t vmach;

    if (*(volatile uint8_t *)voice == 0u)
        return 0xffu;
    vmach = *(volatile uint8_t *)(voice + VOICE_MACH_OFFSET);
    if (vmach != 1u)
        return 0xffu;
    settings = *(volatile uint32_t *)(voice + VOICE_SETTINGS_OFFSET);
    if (settings < SETTINGS_BASE)
        return 0xffu;
    offset = settings - SETTINGS_BASE;
    if (offset >= TOTAL_SLOTS * SETTINGS_STRIDE)
        return 0xffu;
    vslot = *(volatile uint8_t *)(voice + VOICE_SLOT_OFFSET);
    if (vslot < TOTAL_SLOTS && settings == SETTINGS_BASE + vslot * SETTINGS_STRIDE)
        return vslot;
    if (offset % SETTINGS_STRIDE != 0u)
        return 0xffu;
    return offset / SETTINGS_STRIDE;
}

static uint32_t gr_recorder_live_frames(uint32_t slot, uint32_t *out_live_pos)
{
    uint32_t rec;
    uint32_t bank_bit;
    uint32_t base;

    *out_live_pos = 0u;
    if (slot < RECORDER_SLOT_BASE || slot >= TOTAL_SLOTS)
        return 0u;
    rec = slot - RECORDER_SLOT_BASE;
    bank_bit = (*(volatile uint32_t *)REC_BANK_BITS >> rec) & 1u;
    base = REC_STATE_BASE + bank_bit * REC_BANK_STRIDE + rec * REC_STATE_STRIDE;
    if (*(volatile int8_t *)(base + 2u) > 0) {
        uint32_t live_pos = *(volatile uint32_t *)(base + 24u);
        uint32_t prev_len = *(volatile uint32_t *)(base + 32u);
        *out_live_pos = live_pos;
        return prev_len != 0u ? prev_len : live_pos;
    }
    return 0u;
}

static uint32_t gr_sample_meta(GrTrack *state, uint32_t slot)
{
    volatile uint32_t *record;
    uint32_t flags;
    uint32_t raw_frames;
    uint32_t frames;
    uint32_t live_pos = 0u;

    if (slot >= TOTAL_SLOTS)
        return 0u;
    record = (volatile uint32_t *)(POOL_STATE + slot * POOL_STATE_STRIDE);
    if (record[2] != 0u)
        return 0u;
    raw_frames = record[4];
    frames = raw_frames;
    if (slot >= RECORDER_SLOT_BASE) {
        uint32_t avail = gr_recorder_live_frames(slot, &live_pos);
        if (avail != 0u && (frames == 0u || avail < frames))
            frames = avail;
    }
    state->rec_live_pos = live_pos;
    if (frames == 0u)
        return 0u;
    flags = record[0];
    state->raw_pool_frames = raw_frames;
    state->pool_flags = flags;
    state->pool_gen = record[5];
    state->published_gen = slot < RECORDER_SLOT_BASE
        ? *(volatile uint32_t *)(POOL_PUB_GEN + slot * 4u)
        : 0u;
    state->pool_ready = *(volatile uint32_t *)POOL_READY_FLAG != 0u ? 1u : 0u;
    if (slot < RECORDER_SLOT_BASE &&
        state->published_gen != 0u &&
        state->pool_gen != state->published_gen)
        return 0u;
    state->sample_frames = frames > 0x00ffffffu ? 0x00ffffffu : frames;
    state->bytes_per_frame = ((flags & 2u) ? 2u : 3u) * ((flags & 1u) ? 2u : 1u);
    return 1u;
}

static int gr_state_valid(GrTrack *state, uint32_t track)
{
    uint32_t slot = state->slot;
    uint32_t bank;
    uint32_t part;
    uint32_t ping;
    uint32_t voice;
    uint32_t vgen;
    volatile uint32_t *record;

    if (slot >= TOTAL_SLOTS)
        return 0;
    if (*(volatile uint8_t *)KILL_MASK & (1u << track))
        return 0;
    if (state->pool_ready != 0u && *(volatile uint32_t *)POOL_READY_FLAG == 0u)
        return 0;
    if (!gr_audio_context(track, &bank, &part))
        return 0;
    if (bank != state->bank || part != state->part)
        return 0;
    if (*(volatile uint16_t *)ENG_BANK_PART != state->eng_bank_part &&
        *(volatile uint8_t *)(ENG_TRK_BANK + track) >= 16u)
        return 0;
    if (gr_part_mach_for(bank, part, track) != state->part_mach)
        return 0;
    if ((uint32_t)gr_is_signed(bank, part, track) != state->part_signed)
        return 0;
    if (gr_slot_for(bank, part, track) != state->base_slot)
        return 0;
    ping = *(volatile uint32_t *)PING_NOW & 1u;
    if (*(volatile uint8_t *)(LIVE_MACH_BASE + ping * 8u + track) != state->live_mach)
        return 0;

    record = (volatile uint32_t *)(POOL_STATE + slot * POOL_STATE_STRIDE);
    if (record[2] != 0u || record[0] != state->pool_flags)
        return 0;
    if (slot < RECORDER_SLOT_BASE) {
        if (record[4] == 0u ||
            record[4] != state->raw_pool_frames ||
            record[5] != state->pool_gen ||
            *(volatile uint32_t *)(POOL_PUB_GEN + slot * 4u) != state->published_gen)
            return 0;
        if (*(volatile uint8_t *)(SETTINGS_BASE + slot * SETTINGS_STRIDE) == 0u)
            return 0;
    } else {
        uint32_t live_pos = 0u;
        uint32_t avail = gr_recorder_live_frames(slot, &live_pos);
        if (record[4] == 0u && avail == 0u)
            return 0;
    }

    voice = VOICE_BASE + track * VOICE_STRIDE;
    if (*(volatile uint8_t *)(voice + VOICE_MACH_OFFSET) != state->voice_mach ||
        *(volatile uint32_t *)(voice + VOICE_SETTINGS_OFFSET) != state->voice_settings)
        return 0;

    vgen = *(volatile uint32_t *)(voice + VOICE_GEN_OFFSET);
    if (*(volatile uint8_t *)voice != 0u) {
        if (!state->voice_was_alive || vgen != state->voice_gen)
            return 0;
    } else if (state->voice_was_alive) {
        if ((vgen - state->voice_gen) > 1u)
            return 0;
        state->voice_was_alive = 0u;
        state->voice_gen = vgen;
    } else if (vgen != state->voice_gen) {
        return 0;
    }
    return 1;
}

static void gr_pool_fetch(GrTrack *state, uint32_t query,
                          uint32_t *data, uint32_t *frames)
{
    gr_pool_read(state->slot, query, data, frames);
    if ((*data == 0u || *frames == 0u) &&
        state->slot >= RECORDER_SLOT_BASE && state->slot < TOTAL_SLOTS &&
        query < state->sample_frames && state->bytes_per_frame != 0u) {
        uint32_t row_table = *(volatile uint32_t *)POOL_ROW_TABLE_PTR;
        uint32_t page_table = *(volatile uint32_t *)POOL_PAGE_TABLE_PTR;
        if (row_table != 0u && page_table != 0u) {
            uint32_t frames_per_page = ARENA_PAGE_BYTES / state->bytes_per_frame;
            uint32_t page_index = query / frames_per_page;
            uint32_t in_page = query % frames_per_page;
            uint32_t row_base = ((volatile uint32_t *)row_table)[state->slot];
            uint32_t block = ((volatile uint16_t *)page_table)[row_base + page_index];
            if (block != 0u) {
                uint32_t arena_base = (uint32_t)(uintptr_t)ARENA_BASE;
                uint32_t avail_page = frames_per_page - in_page;
                uint32_t avail_end = state->sample_frames - query;
                *data = arena_base + block * ARENA_PAGE_BYTES +
                        in_page * state->bytes_per_frame;
                *frames = avail_page < avail_end ? avail_page : avail_end;
            }
        }
    }
}

static inline void gr_decode_frame24(const uint8_t *sample,
                                     uint32_t stereo,
                                     int32_t *out_l, int32_t *out_r)
{
    int32_t left = ((int32_t)(int8_t)sample[0] << 16) |
                   ((int32_t)sample[1] << 8) |
                   (int32_t)sample[2];
    int32_t right = stereo ? (((int32_t)(int8_t)sample[3] << 16) |
                              ((int32_t)sample[4] << 8) |
                              (int32_t)sample[5]) : left;
    *out_l = left;
    *out_r = right;
}

static inline void gr_decode_frame(const uint8_t *sample,
                                   uint32_t pool_flags,
                                   int32_t *out_l, int32_t *out_r)
{
    if (pool_flags == 3u) {
        uint32_t pair = *(const uint32_t *)sample;
        *out_l = ((int32_t)pair >> 16) << 8;
        *out_r = ((int32_t)(int16_t)pair) << 8;
    } else if (pool_flags == 2u) {
        int32_t mono = ((int32_t)*(const int16_t *)sample) << 8;
        *out_l = mono;
        *out_r = mono;
    } else {
        gr_decode_frame24(sample, pool_flags & 1u, out_l, out_r);
    }
}

static __attribute__((noinline)) void gr_read_frame_slow(
    GrTrack *state, uint32_t grain_index, uint32_t frame, uint32_t rev,
    uint32_t *cache_start, uint32_t *cache_frames, uint32_t *cache_data,
    int32_t *out_l, int32_t *out_r)
{
    uint32_t data = 0u;
    uint32_t frames = 0u;
    uint32_t query;
    const uint8_t *sample;

    if (frame >= state->sample_frames) {
        *out_l = 0;
        *out_r = 0;
        return;
    }
    if (cache_frames[grain_index] == 0u ||
        frame < cache_start[grain_index] ||
        frame - cache_start[grain_index] >= cache_frames[grain_index]) {
        query = rev ? (frame & ~255u) : frame;
        gr_pool_fetch(state, query, &data, &frames);
        if ((data == 0u || frames == 0u || frame - query >= frames) &&
            query != frame) {
            query = frame & ~7u;
            gr_pool_fetch(state, query, &data, &frames);
            if ((data == 0u || frames == 0u || frame - query >= frames) &&
                query != frame) {
                query = frame;
                gr_pool_fetch(state, query, &data, &frames);
            }
        }
        if (data == 0u || frames == 0u || frame - query >= frames) {
            *out_l = 0;
            *out_r = 0;
            return;
        }
        cache_start[grain_index] = query;
        cache_frames[grain_index] = frames;
        cache_data[grain_index] = data;
    }

    sample = (const uint8_t *)(cache_data[grain_index] +
             (frame - cache_start[grain_index]) * state->bytes_per_frame);
    gr_decode_frame(sample, state->pool_flags, out_l, out_r);
}

static __attribute__((noinline)) void gr_spawn(GrTrack *state, GrGrain *grain,
                                               uint32_t grain_frames, uint32_t pitch)
{
    uint32_t scatter = state->scatter_frames & 127u;
    uint32_t grain_rev = state->scatter_frames & TRACK_GRAIN_REV_BIT;
    uint32_t shimmer = (state->fx_params >> 8) & 127u;
    uint32_t spread = state->fx_params & 127u;
    uint32_t win_start = state->win_start;
    uint32_t win_end = state->win_end;
    uint32_t win_len = win_end > win_start ? (win_end - win_start) : 1u;
    uint32_t span;
    uint32_t source_need;
    uint32_t max_start;
    uint32_t effective_frames;
    uint32_t first_frame;
    uint32_t pan_packed = 0u;
    int32_t random_offset;
    int32_t base_rel;
    int32_t start;

    state->random = state->random * 1664525u + 1013904223u;
    span = win_len / 1016u * scatter;
    span += win_len % 1016u * scatter / 1016u;
    random_offset = span ? (int32_t)(state->random % (span * 2u + 1u)) -
                           (int32_t)span : 0;

    if (shimmer != 0u) {
        state->random = state->random * 1664525u + 1013904223u;
        if (((state->random >> 16) & 127u) < shimmer)
            pitch <<= 1;
    }
    if (spread != 0u) {
        uint32_t mag;
        int32_t pan;
        state->random = state->random * 1664525u + 1013904223u;
        mag = ((spread + 1u) * ((state->random >> 16) & 0xffffu)) >> 16;
        if (mag == 0u)
            mag = (spread + 1u) >> 1;
        state->pan_sign ^= 1u;
        pan = state->pan_sign ? (int32_t)mag : -(int32_t)mag;
        pan_packed = ((uint32_t)(uint8_t)(int8_t)pan) << 8;
    }

    base_rel = (int32_t)(state->scan_position >> POSITION_SHIFT) - (int32_t)win_start;
    start = base_rel + random_offset;
    if (start < 0)
        start = 0;

    source_need = gr_grain_span(grain_frames, pitch);
    if (win_len > source_need) {
        max_start = win_len - source_need;
        effective_frames = grain_frames;
    } else {
        max_start = 0u;
        effective_frames = (win_len << 16) / pitch;
        if (effective_frames == 0u)
            effective_frames = 1u;
        if (effective_frames > grain_frames)
            effective_frames = grain_frames;
    }
    if ((uint32_t)start > max_start)
        start = (int32_t)max_start;

    first_frame = win_start + (uint32_t)start;
    if (grain_rev) {
        uint32_t back_span = effective_frames > 1u ?
                             (((effective_frames - 1u) * pitch) >> 16) : 0u;
        first_frame += back_span;
        if (first_frame >= win_end)
            first_frame = win_end - 1u;
    }

    grain->position = first_frame << POSITION_SHIFT;
    grain->step = pitch;
    grain->subposition = (grain_rev ? GRAIN_REVERSE_BIT : 0u) | pan_packed;
    grain->phase = 0u;
    grain->phase_step = PHASE_CYCLE / effective_frames;
    grain->remaining = effective_frames;
}

static void gr_configure(GrTrack *state, uint32_t parameters)
{
    uint32_t size = gr_param(parameters, 2u);
    uint32_t speed = gr_param(parameters, 3u);
    uint32_t density = gr_param(parameters, 4u);
    uint32_t scatter = gr_param(parameters, 5u);
    uint32_t loop_mode = gr_setup_param(parameters, 0u) & 3u;
    uint32_t slice_win = 0u;
    uint32_t shimmer = 0u;
    uint32_t grain_rev = 0u;
    uint32_t scan_rev = 0u;
    uint32_t spread = 0u;
    uint32_t gf;
    uint32_t dens;
    uint32_t hop;

    if (state->part_signed) {
        slice_win = gr_setup_param(parameters, 1u) != 0u ? TRACK_SLICE_WIN_BIT : 0u;
        shimmer = gr_setup_param(parameters, 2u);
        grain_rev = gr_setup_param(parameters, 3u) != 0u ? TRACK_GRAIN_REV_BIT : 0u;
        scan_rev = gr_setup_param(parameters, 4u) != 0u ? TRACK_SCAN_REV_BIT : 0u;
        spread = gr_setup_param(parameters, 5u);
    }

    gf = (size + 1u) << 6;
    dens = 1u + ((density * 4u) >> 7);
    if (dens == 1u)
        hop = gf;
    else if (dens == 2u)
        hop = gf >> 1;
    else if (dens == 4u)
        hop = gf >> 2;
    else
        hop = (gf * 43691u) >> 17;
    if (hop == 0u)
        hop = 1u;

    state->grain_frames = gf;
    state->density = dens;
    state->hop_frames = hop;
    state->scan_step = speed * 4u;
    state->scatter_frames = scatter | grain_rev | scan_rev | slice_win |
                            (loop_mode << TRACK_LOOP_SHIFT);
    state->fx_params = (shimmer << 8) | spread;
}

static void gr_resolve_window(GrTrack *state, uint32_t slot, uint32_t voice,
                              uint32_t scan, int *used_slice)
{
    uint32_t s0 = 0u;
    uint32_t s1 = state->sample_frames;

    *used_slice = 0;
    if ((state->scatter_frames & TRACK_SLICE_WIN_BIT) != 0u &&
        slot < TOTAL_SLOTS) {
        uint32_t settings = SETTINGS_BASE + slot * SETTINGS_STRIDE;
        int32_t slice_count = *(volatile int32_t *)(settings + SETTINGS_SLICE_COUNT);
        if (slice_count > 0) {
            uint32_t sc = (uint32_t)slice_count > 64u ? 64u : (uint32_t)slice_count;
            uint32_t sidx = scan >> 1;
            if (sidx >= sc)
                sidx = sc - 1u;
            s0 = *(volatile uint32_t *)(settings + SETTINGS_SLICES_OFFSET + sidx * 12u);
            s1 = *(volatile uint32_t *)(settings + SETTINGS_SLICES_OFFSET + sidx * 12u + 4u);
            *used_slice = 1;
        } else {
            uint32_t t0 = *(volatile uint32_t *)(settings + SETTINGS_TRIM_START);
            uint32_t t1 = *(volatile uint32_t *)(settings + SETTINGS_TRIM_END);
            if (t1 > t0 && (t0 != 0u || t1 < state->sample_frames)) {
                s0 = t0;
                s1 = t1;
            } else {
                uint32_t v0 = *(volatile uint32_t *)(voice + 40u);
                uint32_t v1 = *(volatile uint32_t *)(voice + 44u);
                if (v1 > v0) {
                    s0 = v0;
                    s1 = v1;
                }
            }
        }
    }
    if (s1 > state->sample_frames)
        s1 = state->sample_frames;
    if (s0 >= s1) {
        s0 = 0u;
        s1 = state->sample_frames;
        *used_slice = 0;
    }
    state->win_start = s0;
    state->win_end = s1;
}

static void gr_begin(GrTrack *state, uint32_t slot, uint32_t parameters,
                     uint32_t track, uint32_t bank, uint32_t part,
                     uint32_t part_signed)
{
    uint32_t scan;
    uint32_t pitch;
    uint32_t source_need;
    uint32_t win_len;
    uint32_t scan_limit;
    uint32_t offset;
    uint32_t ping;
    uint32_t voice;
    int used_slice = 0;

    gr_reset(state);
    state->slot = slot;
    if (!gr_sample_meta(state, slot))
        return;

    state->part_signed = part_signed;
    gr_configure(state, parameters);
    pitch = gr_pitch_for(parameters);
    scan = gr_param(parameters, 1u);
    voice = VOICE_BASE + track * VOICE_STRIDE;
    gr_resolve_window(state, slot, voice, scan, &used_slice);

    win_len = state->win_end - state->win_start;
    source_need = gr_grain_span(state->grain_frames, pitch);
    scan_limit = win_len > source_need ? (win_len - source_need) : 0u;
    if (used_slice)
        offset = 0u;
    else
        offset = scan_limit / 127u * scan + (scan_limit % 127u) * scan / 127u;

    if (state->scatter_frames & TRACK_SCAN_REV_BIT)
        state->scan_position = (state->win_start + (scan_limit - offset)) << POSITION_SHIFT;
    else
        state->scan_position = (state->win_start + offset) << POSITION_SHIFT;
    state->scan_dir = 0u;
    state->pan_sign = 0u;
    state->random = 0x9e3779b9u ^ slot ^ (track * 0x45d9f3bu);
    state->until_spawn = 0u;
    state->next_grain = 0u;

    ping = *(volatile uint32_t *)PING_NOW & 1u;
    if (*(volatile int16_t *)(voice + 36u) < 0) {
        uint32_t trim_start = *(volatile uint32_t *)(voice + 40u);
        *(volatile uint32_t *)(voice + 64u) = trim_start;
        *(volatile uint32_t *)(voice + 68u) = trim_start;
        *(volatile uint32_t *)(voice + 72u) = trim_start;
        *(volatile int16_t *)(voice + 36u) = 0x4000;
    }
    state->bank = bank;
    state->part = part;
    state->eng_bank_part = *(volatile uint16_t *)ENG_BANK_PART;
    state->part_mach = gr_part_mach_for(bank, part, track);
    state->base_slot = gr_slot_for(bank, part, track);
    state->live_mach = *(volatile uint8_t *)(LIVE_MACH_BASE + ping * 8u + track);
    state->voice_mach = *(volatile uint8_t *)(voice + VOICE_MACH_OFFSET);
    state->voice_settings = *(volatile uint32_t *)(voice + VOICE_SETTINGS_OFFSET);
    state->voice_gen = *(volatile uint32_t *)(voice + VOICE_GEN_OFFSET);
    state->voice_was_alive = 1u;
    state->active = 1u;
}

static inline int32_t gr_interp24(int32_t s0, int32_t s1, uint32_t fraction)
{
    int32_t diff = s1 - s0;
    return s0 + (diff >> 8) * (int32_t)fraction +
           (((diff & 255) * (int32_t)fraction) >> 8);
}

static inline int32_t gr_norm24(int32_t sum_q5, uint32_t total_weight)
{
    uint32_t inv;

    if (total_weight == 0u)
        return 0;
    if (total_weight <= GRAIN_HANN_ONE)
        return sum_q5 >> 5;
    inv = gr_inv_weight[total_weight - (GRAIN_HANN_ONE + 1u)];
    return (((sum_q5 >> 15) * (int32_t)inv) +
            (((sum_q5 & 0x7fff) * (int32_t)inv) >> 15)) >> 6;
}

static uint32_t gr_any_remaining(const GrTrack *state)
{
    return state->grains[0].remaining |
           state->grains[1].remaining |
           state->grains[2].remaining |
           state->grains[3].remaining;
}

static __attribute__((noinline)) void gr_mix(GrTrack *state, uint32_t parameters,
                                             uint32_t track, uint32_t cursor)
{
    uint32_t cache_start[GRAIN_COUNT];
    uint32_t cache_frames[GRAIN_COUNT];
    uint32_t cache_data[GRAIN_COUNT];
    uint32_t count;
    uint32_t voice;
    uint32_t pitch = gr_pitch_for(parameters);
    uint32_t loop_mode;
    uint32_t scan_rev;
    uint32_t source_need;
    uint32_t win_len;
    uint32_t lo_q8;
    uint32_t hi_q8;
    uint32_t end_q8;
    uint32_t loop_span_q8;
    uint32_t bpf;
    uint32_t pflags;
    uint32_t i;
    uint32_t g;

    gr_configure(state, parameters);
    if (state->slot >= RECORDER_SLOT_BASE) {
        if ((state->scatter_frames & TRACK_SLICE_WIN_BIT) == 0u)
            state->win_end = state->sample_frames;
        else if (state->win_end > state->sample_frames)
            state->win_end = state->sample_frames;
        if (state->rec_live_pos != 0u && gr_param(parameters, 1u) == 127u) {
            uint32_t need = gr_grain_span(state->grain_frames, pitch) + 16u;
            uint32_t follow = state->rec_live_pos > need ?
                              (state->rec_live_pos - need) : 0u;
            if (follow < state->win_start)
                follow = state->win_start;
            if (follow >= state->win_end && state->win_end > 0u)
                follow = state->win_end - 1u;
            state->scan_position = follow << POSITION_SHIFT;
            state->scan_dir = 0u;
        }
    }

    voice = VOICE_BASE + track * VOICE_STRIDE;
    loop_mode = (state->scatter_frames >> TRACK_LOOP_SHIFT) & 3u;
    scan_rev = (state->scatter_frames & TRACK_SCAN_REV_BIT) != 0u ? 1u : 0u;
    if (loop_mode >= 2u && state->scan_dir == 2u)
        state->scan_dir = 0u;
    win_len = state->win_end > state->win_start ?
              (state->win_end - state->win_start) : 0u;
    source_need = gr_grain_span(state->grain_frames, pitch);
    lo_q8 = state->win_start << POSITION_SHIFT;
    end_q8 = state->win_end << POSITION_SHIFT;
    hi_q8 = (state->win_start + (win_len > source_need ? (win_len - source_need) : 0u)) << POSITION_SHIFT;
    loop_span_q8 = hi_q8 - lo_q8;
    bpf = state->bytes_per_frame;
    pflags = state->pool_flags;

    if (cursor != 0u) {
        count = *(volatile uint8_t *)(cursor + 3u);
        if (count != 0u &&
            loop_mode < 2u &&
            ((!scan_rev && state->scan_position >= end_q8) ||
             (scan_rev && state->scan_dir == 2u)) &&
            gr_any_remaining(state) == 0u) {
            volatile uint32_t *out = (volatile uint32_t *)(cursor + 16u);
            for (i = 0u; i < count * 2u; ++i)
                out[i] = 0u;
        } else {
            for (g = 0u; g < GRAIN_COUNT; ++g) {
                cache_start[g] = 0u;
                cache_frames[g] = 0u;
                cache_data[g] = 0u;
            }
            for (i = 0u; i < count; ++i) {
                uint32_t total_weight = 0u;
                int32_t left_sum = 0;
                int32_t right_sum = 0;
                int32_t left;
                int32_t right;

                if (*(volatile uint8_t *)voice != 0u && win_len != 0u) {
                    uint32_t can_spawn;
                    if (loop_mode >= 2u)
                        can_spawn = 1u;
                    else if (scan_rev)
                        can_spawn = (state->scan_dir != 2u);
                    else
                        can_spawn = (state->scan_position < end_q8);

                    if (state->until_spawn == 0u && can_spawn) {
                        uint32_t idx = state->next_grain;
                        gr_spawn(state, &state->grains[idx],
                                 state->grain_frames, pitch);
                        cache_frames[idx] = 0u;
                        state->next_grain = (idx + 1u) & 3u;
                        state->until_spawn = state->hop_frames;
                    }
                    if (state->until_spawn != 0u)
                        --state->until_spawn;

                    if (loop_mode == 2u) {
                        if (loop_span_q8 == 0u) {
                            state->scan_position = lo_q8;
                        } else if (!scan_rev) {
                            uint32_t pos = state->scan_position;
                            if (pos < lo_q8 || pos > hi_q8)
                                pos = lo_q8;
                            if (state->scan_step <= hi_q8 - pos) {
                                state->scan_position = pos + state->scan_step;
                            } else {
                                uint32_t over = state->scan_step - (hi_q8 - pos);
                                state->scan_position = over < loop_span_q8 ?
                                                       (lo_q8 + over) : lo_q8;
                            }
                        } else {
                            uint32_t pos = state->scan_position;
                            if (pos < lo_q8 || pos > hi_q8)
                                pos = hi_q8;
                            if (state->scan_step <= pos - lo_q8) {
                                state->scan_position = pos - state->scan_step;
                            } else {
                                uint32_t under = state->scan_step - (pos - lo_q8);
                                state->scan_position = under < loop_span_q8 ?
                                                       (hi_q8 - under) : hi_q8;
                            }
                        }
                    } else if (loop_mode == 3u) {
                        if (loop_span_q8 == 0u) {
                            state->scan_position = lo_q8;
                        } else {
                            uint32_t pos = state->scan_position;
                            uint32_t moving_rev = scan_rev ^ (state->scan_dir & 1u);
                            if (pos < lo_q8)
                                pos = lo_q8;
                            if (pos > hi_q8)
                                pos = hi_q8;
                            if (!moving_rev) {
                                if (state->scan_step <= hi_q8 - pos) {
                                    state->scan_position = pos + state->scan_step;
                                } else {
                                    uint32_t over = state->scan_step - (hi_q8 - pos);
                                    state->scan_position = over < loop_span_q8 ?
                                                           (hi_q8 - over) : lo_q8;
                                    state->scan_dir ^= 1u;
                                }
                            } else {
                                if (state->scan_step <= pos - lo_q8) {
                                    state->scan_position = pos - state->scan_step;
                                } else {
                                    uint32_t under = state->scan_step - (pos - lo_q8);
                                    state->scan_position = under < loop_span_q8 ?
                                                           (lo_q8 + under) : hi_q8;
                                    state->scan_dir ^= 1u;
                                }
                            }
                        }
                    } else if (scan_rev) {
                        if (state->scan_step != 0u && state->scan_dir != 2u) {
                            if (state->scan_position > lo_q8 &&
                                state->scan_step <= state->scan_position - lo_q8) {
                                state->scan_position -= state->scan_step;
                            } else {
                                state->scan_position = lo_q8;
                                state->scan_dir = 2u;
                            }
                        }
                    } else if (state->scan_position < end_q8) {
                        uint32_t remaining = end_q8 - state->scan_position;
                        state->scan_position += state->scan_step < remaining ?
                                                state->scan_step : remaining;
                    }
                }

                for (g = 0u; g < GRAIN_COUNT; ++g) {
                    GrGrain *grain = &state->grains[g];
                    uint32_t frame;
                    uint32_t fraction;
                    uint32_t weight;
                    uint32_t w_l;
                    uint32_t w_r;
                    uint32_t sub;
                    uint32_t rev;
                    uint32_t advance;
                    uint32_t cs;
                    uint32_t cf;
                    int32_t pan;
                    int32_t l0;
                    int32_t r0;
                    int32_t l1;
                    int32_t r1;

                    if (grain->remaining == 0u)
                        continue;
                    frame = grain->position >> POSITION_SHIFT;
                    fraction = grain->position & (POSITION_ONE - 1u);
                    sub = grain->subposition;
                    rev = sub & GRAIN_REVERSE_BIT;
                    cs = cache_start[g];
                    cf = cache_frames[g];

                    if (cf != 0u && frame >= cs && (frame - cs + 1u) < cf &&
                        frame + 1u < state->win_end) {
                        const uint8_t *p =
                            (const uint8_t *)(cache_data[g] + (frame - cs) * bpf);
                        if (pflags == 3u) {
                            uint32_t p0 = *(const uint32_t *)p;
                            l0 = (int32_t)p0 >> 16;
                            r0 = (int32_t)(int16_t)p0;
                            if (fraction != 0u) {
                                uint32_t p1 = *(const uint32_t *)(p + 4u);
                                left = (l0 << 8) + (((int32_t)p1 >> 16) - l0) * (int32_t)fraction;
                                right = (r0 << 8) + ((int32_t)(int16_t)p1 - r0) * (int32_t)fraction;
                            } else {
                                left = l0 << 8;
                                right = r0 << 8;
                            }
                        } else if (pflags == 2u) {
                            l0 = *(const int16_t *)p;
                            if (fraction != 0u) {
                                l1 = *(const int16_t *)(p + 2u);
                                left = (l0 << 8) + (l1 - l0) * (int32_t)fraction;
                            } else {
                                left = l0 << 8;
                            }
                            right = left;
                        } else {
                            gr_decode_frame24(p, pflags & 1u, &l0, &r0);
                            if (fraction != 0u) {
                                gr_decode_frame24(p + bpf, pflags & 1u, &l1, &r1);
                                left = gr_interp24(l0, l1, fraction);
                                right = gr_interp24(r0, r1, fraction);
                            } else {
                                left = l0;
                                right = r0;
                            }
                        }
                    } else {
                        gr_read_frame_slow(state, g, frame, rev,
                                           cache_start, cache_frames, cache_data,
                                           &l0, &r0);
                        if (fraction != 0u && frame + 1u < state->win_end) {
                            gr_read_frame_slow(state, g, frame + 1u, rev,
                                               cache_start, cache_frames, cache_data,
                                               &l1, &r1);
                            left = gr_interp24(l0, l1, fraction);
                            right = gr_interp24(r0, r1, fraction);
                        } else {
                            left = l0;
                            right = r0;
                        }
                    }

                    weight = gr_hann_table[(grain->phase >> 14) & 1023u];
                    total_weight += weight;
                    pan = (int32_t)(int8_t)(sub >> 8);
                    if (pan == 0) {
                        int32_t w = (int32_t)weight;
                        left_sum += (left * w) >> 2;
                        right_sum += (right * w) >> 2;
                    } else if (pan < 0) {
                        w_r = (weight * (256u - ((uint32_t)(-pan) << 1))) >> 8;
                        left_sum += (left * (int32_t)weight) >> 2;
                        right_sum += (right * (int32_t)w_r) >> 2;
                    } else {
                        w_l = (weight * (256u - ((uint32_t)pan << 1))) >> 8;
                        left_sum += (left * (int32_t)w_l) >> 2;
                        right_sum += (right * (int32_t)weight) >> 2;
                    }

                    advance = (sub & 255u) + grain->step;
                    grain->subposition = (sub & ~255u) | (advance & 255u);
                    advance >>= 8;
                    grain->phase += grain->phase_step;
                    --grain->remaining;
                    if (rev) {
                        if (grain->position < lo_q8 || advance > grain->position - lo_q8)
                            grain->remaining = 0u;
                        else
                            grain->position -= advance;
                    } else {
                        if (advance >= end_q8 - grain->position)
                            grain->remaining = 0u;
                        else
                            grain->position += advance;
                    }
                }

                left = gr_norm24(left_sum, total_weight);
                right = gr_norm24(right_sum, total_weight);
                {
                    volatile uint32_t *out =
                        (volatile uint32_t *)(cursor + 16u + i * 8u);
                    out[0] = (uint32_t)left << 8;
                    out[1] = (uint32_t)right << 8;
                }
            }
        }
    }

    if (*(volatile uint8_t *)voice == 0u && gr_any_remaining(state) == 0u)
        state->active = 0u;
}

int32_t gr_render_track(uint32_t track, uint32_t ping, uint32_t start, uint32_t end)
{
    typedef int32_t (*Renderer)(uint32_t, uint32_t, uint32_t, uint32_t);
    Renderer stock = (Renderer)STOCK_RENDERER;
    uint32_t bank = 0u;
    uint32_t part = 0u;
    uint32_t slot;
    uint32_t part_signed;
    uint32_t parameters;
    uint32_t event;
    uint32_t voice;
    uint16_t w0, w1, w2, w3, w4, w5;
    uint8_t u0, u1, u2, u3, u4, u5;
    volatile uint16_t *parameter_words;
    volatile uint8_t *setup_bytes;
    int32_t result;
    uint32_t render_state;
    uint32_t cursor;
    GrTrack *state;

    if (track >= TRACKS)
        return stock(track, ping, start, end);

    state = &gr_state[track];
    event = *(volatile uint8_t *)(NIBBLE_BASE + track);
    parameters = *(volatile uint32_t *)FP_POINTER;
    cursor = *(volatile uint32_t *)CURSOR_POINTER;

    if (end == 16u && (event & 0x10u)) {
        slot = gr_trig_slot(track);
        if (slot < TOTAL_SLOTS && parameters != 0u &&
            gr_audio_context(track, &bank, &part)) {
            part_signed = (uint32_t)gr_is_signed(bank, part, track);
            if (part_signed || gr_name_matches(slot)) {
                gr_begin(state, slot, parameters, track, bank, part, part_signed);
                if (state->active) {
                    render_state = *(volatile uint32_t *)RENDER_STATE_POINTER;
                    if (render_state != 0u)
                        *(volatile uint32_t *)(render_state + 4u) = 0u;
                }
            } else {
                gr_reset(state);
                return stock(track, ping, start, end);
            }
        } else {
            gr_reset(state);
            return stock(track, ping, start, end);
        }
    } else if (state->active && !gr_state_valid(state, track)) {
        gr_reset(state);
        return stock(track, ping, start, end);
    }

    if (!state->active || parameters == 0u)
        return stock(track, ping, start, end);

    voice = VOICE_BASE + track * VOICE_STRIDE;
    if (state->slot >= RECORDER_SLOT_BASE) {
        if (!gr_sample_meta(state, state->slot)) {
            gr_reset(state);
            return stock(track, ping, start, end);
        }
        if (*(volatile uint8_t *)voice != 0u &&
            *(volatile uint32_t *)(voice + 100u) < state->sample_frames) {
            *(volatile uint32_t *)(voice + 100u) = state->sample_frames;
        }
    }

    parameter_words = (volatile uint16_t *)parameters;
    setup_bytes = (volatile uint8_t *)(parameters + SETUP_RECORD_OFFSET);
    w0 = parameter_words[0];
    w1 = parameter_words[1];
    w2 = parameter_words[2];
    w3 = parameter_words[3];
    w4 = parameter_words[4];
    w5 = parameter_words[5];
    u0 = setup_bytes[0];
    u1 = setup_bytes[1];
    u2 = setup_bytes[2];
    u3 = setup_bytes[3];
    u4 = setup_bytes[4];
    u5 = setup_bytes[5];

    parameter_words[0] = 0x4000u;
    parameter_words[1] = 0u;
    parameter_words[2] = 0x7f00u;
    parameter_words[3] = 0x7f00u;
    parameter_words[4] = 0u;
    parameter_words[5] = 0u;
    if (u0 == 3u)
        setup_bytes[0] = 2u;
    if (state->part_signed) {
        setup_bytes[1] = 0u;
        setup_bytes[2] = 0u;
        setup_bytes[3] = 0u;
        setup_bytes[5] = 64u;
    }
    setup_bytes[4] = 0u;

    result = stock(track, ping, start, end);

    parameter_words[0] = w0;
    parameter_words[1] = w1;
    parameter_words[2] = w2;
    parameter_words[3] = w3;
    parameter_words[4] = w4;
    parameter_words[5] = w5;
    setup_bytes[0] = u0;
    setup_bytes[1] = u1;
    setup_bytes[2] = u2;
    setup_bytes[3] = u3;
    setup_bytes[4] = u4;
    setup_bytes[5] = u5;
    render_state = *(volatile uint32_t *)RENDER_STATE_POINTER;
    if (render_state != 0u)
        *(volatile uint32_t *)(render_state + 4u) = 0u;

    state->voice_was_alive = *(volatile uint8_t *)voice != 0u ? 1u : 0u;
    state->voice_gen = *(volatile uint32_t *)(voice + VOICE_GEN_OFFSET);

    gr_mix(state, parameters, track, cursor);
    return result;
}
