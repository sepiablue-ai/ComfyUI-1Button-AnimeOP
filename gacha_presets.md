# AnimeOP Gacha Presets / ガチャシーン・背景・テーマ設定リスト

このファイルを編集して `- ` の行を追加・削除するだけで、**ComfyUIを再起動せずに** 次回の Queue Prompt から即座にガチャ候補へ反映されます。
Edit this Markdown file (add/remove `- ` bullet lines) and run Queue Prompt — changes take effect immediately without restarting ComfyUI.

> **Tips for best quality / 品質維持のコツ:**
> - 性別・衣装・髪型を限定しない表現（`their`, `the character`）を使うとどんなキャラ画像でも安定します。
> - 否定表現（`no ...`, `without ...`）は避け、肯定表現で記述すると映像の破綻を防げます。

---

## Global Themes
<!-- format: key | Display Label | English atmosphere prompt -->
- summer_blue_sky | 夏の青空と入道雲 (Summer Blue Sky) | bright summer blue sky, towering white cumulonimbus clouds, natural crisp daytime sunlight, vivid clean 2D anime cel shading, refreshing azure palette
- golden_hour_sunset | 夕暮れの茜空と逆光 (Golden Hour Sunset) | golden hour sunset sky, warm amber and crimson sunlight, long natural shadows, emotional nostalgic 2D anime cel shading, soft warm rim light
- rainy_night_neon | 雨上がりのネオン夜景 (After-Rain Neon Night) | after the rain at night, vivid reflections on wet pavement, warm glowing city streetlights, cool indigo and magenta 2D anime night cel shading, crisp night air
- spring_cherry_blossom | 春の桜吹雪 (Spring Cherry Blossom) | gentle spring afternoon sky, soft pink cherry blossom petals drifting slowly in the air, natural soft sunlight, warm pastel 2D anime cel shading
- crisp_early_morning | 澄んだ早朝と朝霧 (Crisp Early Morning) | crisp early morning pale blue sky, light distant morning mist, fresh golden-white morning sunlight, clean transparent 2D anime cel shading
- starry_twilight | 星降るマジックアワー (Starry Magic Hour) | magic hour twilight sky transitioning from soft violet to deep indigo, twinkling evening stars, calm clear evening atmosphere, rich 2D anime cel shading
- autumn_crimson_leaves | 秋の紅葉と茜空 (Autumn Crimson Maple) | clear autumn afternoon sky, warm crimson and amber maple foliage drifting gently, crisp autumn sunlight, rich nostalgic 2D anime cel shading, warm seasonal contrast
- winter_soft_snow | 淡雪舞う冬の晴天 (Crisp Winter Snow) | clear pale winter sky, delicate snowflakes drifting gently in crisp cold air, bright winter sunlight, clean transparent cool-toned 2D anime cel shading
- summer_fireworks_night | 夏祭りの夜と打ち上げ花火 (Summer Fireworks Night) | warm summer festival night sky, colorful blooming fireworks in the distant sky, warm glowing festival lanterns, vivid celebratory 2D anime night cel shading
- european_old_town | ヨーロッパ風石畳の旧市街 (European Cobblestone Town) | sunny European-inspired old town atmosphere, warm terracotta roofs and stone clocktowers, crisp Mediterranean blue sky, rich painterly 2D anime cel shading
- sky_citadel_clouds | 雲海の上の天空遺跡 (Sky Citadel above Clouds) | vast sunlit sea of fluffy white clouds below a breathtaking azure sky, ancient weathered white stone arches, grand fantasy 2D anime cel shading, epic bright horizon
- futuristic_neon_city | 近未来サイバー都市 (Futuristic Neon Metropolis) | sleek futuristic anime metropolis at dusk, glowing cyan and magenta architectural lights, sleek elevated skyways, crisp high-contrast sci-fi 2D anime cel shading
- endless_sunflower_field | 満開のひまわり畑と真夏の光 (Endless Sunflower Field) | radiant midsummer sky above endless golden blooming sunflowers, bright warm sunshine, vibrant saturated summer 2D anime cel shading
- aurora_starry_snow | オーロラ揺らめく星空の雪原 (Aurora Starry Snowfield) | deep Arctic night sky illuminated by shimmering emerald and violet aurora curtains and countless stars, pristine snow reflecting soft starlight, dreamy 2D anime cel shading
- mirror_water_horizon | 鏡面の水面と夕焼け空 (Mirror-Water Horizon) | vast shallow crystal mirror-like water perfectly reflecting a dramatic pastel sunset sky and clouds, ethereal serene 2D anime cel shading, expansive horizon
- firefly_forest_twilight | ホタル舞う夕暮れの森 (Firefly Forest Twilight) | peaceful emerald twilight forest, gentle warm golden fireflies floating softly among lush foliage, soft atmospheric depth, enchanting 2D anime cel shading

---

## Backgrounds
<!-- 12 scenes are sampled without duplication from this list -->
- an open-air rooftop with chain-link fencing overlooking a sprawling modern city
- an open-air outdoor train station platform with distant tracks and overhead power lines
- a straight coastal hillside road overlooking the sparkling ocean below
- a wide grassy riverbank promenade beside a calm river and a distant steel truss bridge
- a breezy green hilltop meadow overlooking a distant town skyline
- a quiet outdoor lakeside wooden pier overlooking open water and distant hills
- a sunlit open-air park plaza with paved walkways, fountains, and green trees
- a wide outdoor stone shrine stairway framed by green foliage and red torii gates
- a broad sunlit flower-field hillside overlooking a peaceful valley
- a sunlit open plaza with a towering Ferris wheel rising in the background
- a scenic coastal cape with a tall white lighthouse overlooking the wide ocean
- a grand cobblestone European plaza with a historic stone clock tower and fountain
- a wide windswept grassy ridge with giant white wind turbines turning slowly in the distance
- a hilltop astronomical observatory plaza with a white dome under the open sky
- a charming lantern-lined outdoor market street with warm colorful banners
- a wide white sandy beach along gentle sparkling ocean waves
- a scenic canyon overlook plaza with a majestic waterfall cascading in the distance
- a sweeping golden rapeseed flower field stretching toward distant mountains
- a grand stone archway plaza surrounded by lush ivy-covered classical columns
- a bright courtyard in front of a grand glass botanical conservatory dome
- a picturesque brick-paved avenue lined with antique streetlamps and cafe awnings
- an enchanting outdoor amusement park promenade with a glowing carousel in the background
- a wide sunlit harbor boardwalk with anchored white sailboats swaying gently
- a tranquil botanical garden stone path lined with blooming hydrangeas and arches
- an expansive lakeside beach with small wooden rowboats resting near the shore
- a high mountain summit shrine courtyard overlooking a vast panorama of peaks and clouds
- a sunlit university campus courtyard with brick buildings and tall leafy trees
- a wide open railway crossing road with distant green hills and clear horizon
- a broad sunlit promenade alongside a European-style canal with arched stone bridges
- a peaceful hillside orchard path framed by blooming fruit trees and wooden fences
- a vast open stone amphitheater terrace facing the expansive sky and horizon
- a quiet countryside wooden bus stop beside expansive green rice paddies and mountains

---

## Actions: Quiet
<!-- format: stay|move|run | English action description -->
- stay | sits peacefully on a wooden park bench, gently closing a hardcover book on their lap and looking up at the wide sky with a calm closed-lip expression
- stay | crouches gently beside blooming wildflowers, gazing tenderly at a blossom with a warm closed-lip smile
- stay | sits relaxed on broad sunlit stone steps with elbows resting lightly on knees, gazing silently out at the distant horizon
- stay | stands firmly in place and holds one open palm up toward the sky to catch drifting petals or light with serene eyes
- stay | stands calmly with both hands clasped loosely behind their back, admiring the sweeping panoramic view in quiet stillness
- stay | crouches near the calm water's edge, watching gentle ripples shimmer across the reflective surface with a soft closed-lip expression
- stay | leans back gently against the trunk of a tall leafy tree in dappled sunlight, eyes opening slowly toward the sky
- stay | stands firmly in place and glances warmly back over one shoulder with a gentle closed-lip smile
- stay | holds a folded paper airplane gently in both hands while gazing thoughtfully out over the open vista
- stay | sits calmly on a grassy hillside with knees tucked loosely, watching fluffy clouds drift across the vast sky
- stay | stands tall in the center of the open plaza, lifting their chin gracefully toward the sky with serene eyes and gently closed lips
- stay | places one hand gently over their chest in quiet resolve while gazing steadily forward with closed lips
- stay | raises both hands slightly to frame the distant scenery as if taking a mental photograph, with a faint closed-lip smile
- stay | stands calmly at the sunlit shoreline watching gentle waves roll onto the sand in quiet contemplation
- stay | holds a clear umbrella rested lightly over one shoulder while standing calmly and gazing up at the sky
- stay | stands tall with both feet firmly planted in an iconic serene key-visual stance looking steadily toward the viewer with closed lips

---

## Actions: Medium
<!-- format: stay|move|run | English action description -->
- move | pushes a classic bicycle gently along the scenic sunlit path while gazing quietly at the surrounding scenery
- stay | launches a white paper airplane smoothly into the open air and watches it glide upward with a soft closed-lip smile
- move | strolls gracefully through blooming flowers, lightly brushing fingertips across the blossoms as they walk
- move | descends a wide outdoor stone staircase at a lively easygoing pace with clear steady footsteps
- move | walks along the sunlit sandy shoreline, stepping lightly along the edge of gentle incoming waves
- move | twirls a clear umbrella lightly while strolling along the broad sunlit walkway with a gentle closed-lip smile
- move | extends one hand warmly forward toward the camera in an inviting gesture while stepping gently ahead with closed lips
- move | rises purposefully from a wooden bench and steps briskly onto the sunlit path ahead with calm resolve
- move | walks steadily across the sunlit plaza while gently shielding their eyes from the bright sunlight with one hand
- move | steps lightly along the sunlit walkway with an airy graceful stride and bright expressive eyes
- move | points gracefully toward the distant horizon while strolling along the scenic overlook with a calm closed-lip smile
- move | walks steadily forward from left to right, turning their head slightly toward the camera with a calm confident closed-lip smile
- move | climbs up a broad outdoor stone stairway step by step, looking up steadily toward the sky at the top
- stay | pivots smoothly in a graceful half-turn in the middle of the sunlit plaza, eyes brightening with quiet determination
- move | walks briskly along the stone cobblestone avenue carrying a small shoulder bag with natural everyday poise
- stay | releases a handful of bright petals or autumn leaves into the breeze while watching them drift with a soft closed-lip smile

---

## Actions: Dynamic
<!-- format: stay|move|run | English action description (at most 2 'run' scenes per 12-scene OP) -->
- stay | stands firmly planted in the open plaza as a strong breeze sweeps past, lightly steadying their hair with one hand while gazing resolutely at the distant sky
- move | leaps gracefully into the air in a clean cinematic full-body jump against the vast open sky and lands smoothly
- stay | stands firmly grounded and raises one arm sleekly toward the open sky in a dramatic iconic anime opening silhouette pose
- stay | executes a graceful sweeping full-body turn in place on the wide sunlit plaza, hair and outfit trailing in the wind before locking a confident gaze forward
- move | steps briskly over a sparkling shallow puddle on the sunlit plaza and lands smoothly in stride
- move | climbs briskly up a wide outdoor stone staircase with lively athletic energy and looks back over one shoulder near the top
- stay | throws a paper airplane smoothly toward the bright sky with a sweeping dynamic arm motion and calm closed-lip smile
- move | dashes lightly forward a few steps across the wide sunlit meadow and halts sharply to gaze out toward the sweeping horizon
- move | turns mid-stride and reaches one hand gracefully toward the camera with bright determined eyes and closed lips
- move | steps up onto a wide low stone platform and stands tall facing the sweeping horizon as the wind catches their hair
- stay | stands firmly on the scenic overlook, reaching one hand slowly outward toward the distant horizon as sunlight catches their fingertips
- stay | takes a bold heroic stance on the sunlit plaza with bright determined eyes facing forward and lips gently closed
- run | jogs smoothly from left to right along the straight sunlit path with natural balanced running strides and focused eyes
- run | jogs steadily forward along the wide scenic promenade toward the front-left of the frame with natural athletic motion
- run | jogs briskly along the sunlit sandy beach beside gentle sparkling waves with crisp forward momentum
- run | jogs energetically across the broad flower-lined hilltop path as birds soar across the open sky

---

## Light Effects
- natural crisp sunlight with clean anime cel-shaded shadows and subtle rim light along the character's shoulders
- soft natural daylight with gentle atmospheric depth and clean specular highlights
- warm natural side-lighting casting long crisp shadows across the ground
- gentle natural backlight from the sky with clean balanced exposure and soft silhouette edge
- clear outdoor illumination with rich vibrant anime background colors and natural contrast
- soft natural reflections from sky and water illuminating the scenery evenly
- dappled natural tree-leaf shadows gently patterned across the pavement and clothing
- clear bright open-sky lighting with crisp horizon depth and vivid architectural detail
- soft directional light glancing across architecture and foliage with clean cel-shaded contrast
- calm atmospheric light with distant scenery softly layered in natural aerial perspective
